local_url = "localhost"

NEWEST_EP_NUM := $(shell ls -1 _posts/[0-9]* | tail -1 | awk -F- '{print $$4}' | awk -F. '{print $$1}')
NEXT_EP_NUM := $(shell expr $(NEWEST_EP_NUM) + 1)
NEXT_EP_NUM_PAD := $(shell printf "%04d" $(NEXT_EP_NUM))
NEWEST_AUDIO_FILE := $(shell ls -1 audio/gaikiyokufm* | tail -1)
NEWEST_POST := $(shell ls -1 _posts/[0-9]* | tail -1)
AUDIO_FILES := $(wildcard audio/gaikiyokufm*.mp3)
TRANSCRIPT_FILES := $(patsubst audio/%.mp3,audio/transcript/%.json,$(AUDIO_FILES))
MISSING_TRANSCRIPT_FILES := $(filter-out $(wildcard audio/transcript/gaikiyokufm*.json),$(TRANSCRIPT_FILES))

help:
	@echo "make split ARG=hoge.wav                  : split stereo to mono"
	@echo "make level ARG=hoge.wav                  : normalize loudness with auphonic"
	@echo "make mp3 ARG=hoge.wav                    : convert wav to mp3"
	@echo "make whisper [MODEL=large|mlx|turbo]     : create transcript (most accurate: large, balanced: mlx [default], fastest: turbo)"
	@echo "make metadata [AGENT=agy|claude]         : add metadata (chapters, title, summary) (default: agy)"
	@echo "make post                                : create post for new mp3"
	@echo "make local                               : local test"
	@echo "make x                                   : create x post"
	@echo "make x-check                             : check x post character count"
	@echo "make algolia                             : create algolia index"
	@echo "make video EP=1                          : render lip-synced pixel-art video for YouTube"
	@echo "make cut-prep EP=80                      : sync, transcribe and split raw recordings for the cut (slow)"
	@echo "make cut EP=80                           : build the cut and write audio/material/80_edit.logicx"
	@echo "make cut-diff EP=80                      : compare the cut with the finished audio/material/80.logicx"

post:
	$(eval TODAY := $(shell date +%Y-%m-%d))
	$(eval NEW_FILENAME := _posts/$(TODAY)-$(NEXT_EP_NUM).md)
	$(eval AUDIO_FILENAME := audio/gaikiyokufm-$(NEXT_EP_NUM_PAD).mp3)
	$(eval DURATION := $(shell ffprobe -v quiet -show_entries format=duration -of default=noprint_wrappers=1:nokey=1 $(AUDIO_FILENAME) | awk '{s=int($$1); printf "%02d:%02d:%02d", s/3600, (s%3600)/60, s%60}'))
	$(eval FILESIZE := $(shell ls -l $(AUDIO_FILENAME) | awk '{print $$5}'))
	$(eval TITLE := $(shell ffprobe $(AUDIO_FILENAME) 2>&1 | grep title | head -1 | awk '{for(i = 4; i <= NF - 1; i++) printf "%s ", $$i; print $$NF}'))
	$(eval DESCRIPTION := $(shell ffprobe -v quiet -show_entries format_tags=comment -of default=noprint_wrappers=1:nokey=1 $(AUDIO_FILENAME)))
	@cp template.md $(NEW_FILENAME)
	@sed -i '' -e 's/NEXT_EP_NUM_PAD/$(NEXT_EP_NUM_PAD)/g' $(NEW_FILENAME)
	@sed -i '' -e 's/NEXT_EP_NUM/$(NEXT_EP_NUM)/g' $(NEW_FILENAME)
	@sed -i '' -e 's/DATE/$(TODAY)/g' $(NEW_FILENAME)
	@sed -i '' -e 's/DURATION/$(DURATION)/g' $(NEW_FILENAME)
	@sed -i '' -e 's/FILESIZE/$(FILESIZE)/g' $(NEW_FILENAME)
	@sed -i '' -e 's/TITLE/$(TITLE)/g' $(NEW_FILENAME)
	@sed -i '' -e 's#DESCRIPTION#$(DESCRIPTION)#g' $(NEW_FILENAME)
	nvim $(NEW_FILENAME)

split:
	@sox ${ARG} -c 1 ${ARG:.wav=}-left.wav remix 1
	@sox ${ARG} -c 1 ${ARG:.wav=}-right.wav remix 2

level:
	$(eval OUTDIR := $(dir ${ARG}))
	$(eval BASE := $(basename $(notdir ${ARG})))
	auphonic process ${ARG} --title="" --loudness=-16 --leveler=false --filtering=false --denoise=false --output format=wav,filename=$(BASE)-auphonic.wav --download --download-dir $(OUTDIR) --wait

mp3:
	lame --noreplaygain -q 2 --cbr -b 64 -m m --resample 44.1 --add-id3v2 ${ARG} audio/gaikiyokufm-$(NEXT_EP_NUM_PAD).mp3
	eyeD3 --add-image images/artwork.jpg:FRONT_COVER --title "$(NEXT_EP_NUM). " --comment "//について話しました。" --album "gaikiyoku.fm" audio/gaikiyokufm-$(NEXT_EP_NUM_PAD).mp3

AGENT ?= agy
CLI ?= $(AGENT)

metadata:
	$(CLI) --dangerously-skip-permissions --print "/add-metadata $(NEXT_EP_NUM)"

local:
	open http://localhost:4000/
	bundle exec jekyll serve -I

algolia:
	@git diff --quiet -- _posts || (echo "_posts に未コミットの変更があります。コミットするか元に戻してから実行してください。" && exit 1)
	for i in audio/transcript/*.json; do\
		echo "\n## 文字起こし\n" >> `(echo $${i} | xargs basename | sed -e 's/gaikiyokufm-//g' -e 's/\.json//g' | bc  | while read line; do echo _posts/*-$${line}.md; done)`;\
		cat $${i} |\
			jq -rc '[.segments[] | {seek, text}] | group_by(.seek) | .[] |\
					    reduce .[] as $$seek ({"seek": .[0].seek, "text": ""}; .text += $$seek.text + "\n") |\
							(.seek/100/60/60%24|tostring) + ":" + (.seek/100/60%60|tostring) + ":" + (.seek/100%60|tostring),.text'\
			>> `(echo $${i} | xargs basename | sed -e 's/gaikiyokufm-//g' -e 's/\.json//g' | bc  | while read line; do echo _posts/*-$${line}.md; done)`;\
	done
	bundle exec jekyll algolia; ret=$$?; git checkout -- _posts; exit $$ret

MODEL ?= mlx
WHISPER_MLX_OPTS = --language Japanese --output-format json --initial-prompt "$$(cat whisper_prompt.txt)" --output-dir audio/transcript

ifeq ($(MODEL),large)
WHISPER_CMD = whisper --model large --language Japanese --output_format json --initial_prompt "$$(cat whisper_prompt.txt)" --output_dir audio/transcript
else ifeq ($(MODEL),turbo)
WHISPER_CMD = mlx_whisper --model mlx-community/whisper-large-v3-turbo $(WHISPER_MLX_OPTS)
else
WHISPER_CMD = mlx_whisper --model mlx-community/whisper-large-v3-mlx $(WHISPER_MLX_OPTS)
endif

whisper: $(MISSING_TRANSCRIPT_FILES)

audio/transcript/%.json: audio/%.mp3
	$(WHISPER_CMD) $<
	./scripts/postprocess_transcript.sh audio/transcript/$*

x:
	$(eval EP_NUM := $(shell echo $(NEWEST_AUDIO_FILE) | sed -e 's/.*gaikiyokufm-0*//' -e 's/\.mp3//'))
	$(eval TITLE := $(shell ffprobe $(NEWEST_AUDIO_FILE) 2>&1 | grep title | head -1 | awk '{for (i=4; i<=NF; i++) print $$i}'))
	$(eval DESCRIPTION := $(shell ffprobe -v quiet -show_entries format_tags=comment -of default=noprint_wrappers=1:nokey=1 $(NEWEST_AUDIO_FILE)))
	@echo $(EP_NUM). $(TITLE)
	@echo
	@echo $(DESCRIPTION)
	@echo
	@echo https://gaikiyoku.fm/episode/$(EP_NUM)
	@echo -n \#gaikiyokufm

x-check:
	@make x 2>/dev/null | python3 -c "\
	import sys, re, unicodedata; \
	text = sys.stdin.read().strip(); \
	urls = re.findall(r'https?://\S+', text); \
	plain = re.sub(r'https?://\S+', '', text); \
	weight = sum(2 if unicodedata.east_asian_width(c) in ('F','W') else 1 for c in plain) + 23 * len(urls); \
	print(f'文字数(weighted): {weight}/280'); \
	print(f'OK: 投稿可能です（残り {280 - weight} 文字）') if weight <= 280 else print(f'NG: {weight - 280} オーバーしています')"


# 話者分離 → 口パクの開き具合 → 動画・サムネイル・概要欄の書き出し（出力は video/、git 管理外）
.PHONY: video
video:
	$(eval NUM := $(shell printf "%04d" $(EP)))
	$(eval AUDIO := audio/gaikiyokufm-$(NUM).mp3)
	$(eval POST := $(shell grep -l '^audio_file_path: /$(AUDIO)$$' _posts/*.md | head -1))
	$(eval TITLE := $(shell sed -n 's/^title: *//p' $(POST) | tr -d '"'))
	@test -d scripts/video/node_modules || (cd scripts/video && npm ci)
	@mkdir -p video
	python3 scripts/video/diarize.py $(AUDIO) audio/transcript/gaikiyokufm-$(NUM).json video/gaikiyokufm-$(NUM).speakers.json
	python3 scripts/video/levels.py $(AUDIO) video/gaikiyokufm-$(NUM).speakers.json video/gaikiyokufm-$(NUM).levels.json
	node scripts/video/render.mjs scripts/video/stage.html video/gaikiyokufm-$(NUM).levels.json $(AUDIO) video/gaikiyokufm-$(NUM).mp4 "$(TITLE)"
	python3 scripts/video/description.py $(POST) $(AUDIO) video/gaikiyokufm-$(NUM).txt

# カット編集の下ごしらえ（scripts/logic/README.md）。作業データは audio/material/$(EP)_cut/
.PHONY: cut-prep cut cut-diff
cut-prep:
	cd scripts/logic && python3 sync.py $(EP) && python3 transcribe.py $(EP) && python3 units.py $(EP)

cut:
	cd scripts/logic && python3 build.py $(EP) && python3 genlogic.py $(EP)

cut-diff:
	cd scripts/logic && python3 diff.py $(EP) ../../audio/material/$(EP).logicx
