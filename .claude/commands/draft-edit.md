---
name: draft-edit
description: gaikiyoku.fm の新しい回の編集の下書き。録音を集めてリネームし、同期・文字起こしをして、Claude がカット案を判断し、Logic のプロジェクト {N}.logicx を作る。ユーザーはそれを Logic で仕上げる。
argument-hint: <エピソード番号> [星川さんの音源の Google Drive URL]
---

# 編集の下書き（カット案の .logicx を作る）

ユーザーが Logic で仕上げる前の、カット案（編集の下書き）を作る。仕上げた後の処理は `/post-process`。
スクリプトの詳細は `scripts/logic/README.md`。

## 守ること

- 元の録音（`{N}_hide.wav` `{N}_hoshi.wav` `{N}_mix.wav`）は書き換えない。リネームと移動だけ。
- ユーザーが編集中かもしれない `.logicx` を上書き・リネーム・移動しない（`genlogic.py` は既存の `{N}.logicx` があると止まる）。作り直すときは別名で出し、ユーザーに伝える。
- 時間のかかる処理（cut-prep は30分ほど）は、始める前にそう伝える。バックグラウンドで回す。
- コミットはユーザーに言われたときだけ。`_posts` には触らない。

## 1. 素材を集めてリネームする

`audio/material/` に次の3つをそろえる（48kHz モノラル）。

| 名前 | 元 |
|---|---|
| `{N}_hide.wav` | ユーザーのローカル録音。`audio/material/` に `YYYYMMDD_HHMM_hide_local.wav` として置かれている |
| `{N}_mix.wav` | 同期用の通話録音。同じ日時の `YYYYMMDD_HHMM_mix.wav` |
| `{N}_hoshi.wav` | 星川さんのローカル録音。Google Drive で共有される（`YYYYMMDD_HHMM_local.wav`） |

- Drive のファイルはログインが要るので curl では落とせない（HTML が返る）。Google Drive コネクタの base64 ダウンロードも 200MB 超では使えない。
- Claude in Chrome で `https://drive.usercontent.google.com/download?id={ファイルID}&export=download` を開き、「このままダウンロード」を押す。`~/Downloads` に落ちる。サイズが Drive のメタデータ（`get_file_metadata` の fileSize）と一致するまで待ち、`audio/material/{N}_hoshi.wav` に移す。使ったタブは閉じる。
- ダウンロードフォルダにある `{N} Sun 1310.wav` のようなファイルは別物なので触らない。
- どれが今回の録音か分からないときは、日時とファイルの長さ（ffprobe）で確かめ、迷ったらユーザーに聞く。

## 2. 下ごしらえ（30分ほど）

```sh
make cut-prep EP={N}   # sync.py → transcribe.py → units.py
```

- `{N}_cut/sync.txt` でずれ（lag）を見る。相関 0.5 超の行で lag が途中で変わっていたら、星川さんの PC の音飛び。
- 星川さんが mix より先に録り始めた回は lag がマイナスになる（83話）。

## 3. 判断して decisions.json を書く

`audio/material/{N}_cut/read.txt`（全部）と `hints.txt` を読み、`{N}_cut/decisions.json` を書く。形式は `scripts/logic/README.md`、例は `audio/material/82_cut/decisions.json` など前の回。

判断基準は Claude のメモリの `editing-criteria.md`（過去の回の差分から学んだもの）を必ず読む。要点:

- `show`: 本編は「こんにちは外極FMです」から、最後の「お疲れ様です」の挨拶まで。前後の雑談は切る。本編の終わりの流れにあるやり取り（録音トラブルの話でも）は切らずに【要確認】にとどめる。
- `drop`: 言い直しの言いかけ（前を消して言い直した方を残す。hints.txt が候補）、中身のないつぶやき、whisper が同じ語を繰り返して崩れている所（「港湯港湯…」「somebody somebody」など。その区間を mlx_whisper で切り出して文字起こしし直し、中身を確かめてから決める）。
- あいづち・雑音・息・無音・重なりは build.py が自動で処理する。ユーザーはあいづちと1〜2文字の言いかけをさらに消すことが多い。
- 脱線は迷ったら残し、`check` で理由を書く。
- 本名（「佐々木」など）や友人の名前は `check` に入れる。消すかどうかはユーザーが決める。名前は tr/hoshi.json の単語の時刻で場所を探す。
- `topics`: 話題の頭（ランキング回なら各アイテム）。

## 4. 作る

```sh
make cut EP={N}   # build.py → genlogic.py → audio/material/{N}.logicx
```

`{N}_cut/report.txt` を読み、ユーザーに日本語で報告する:

- 本編の範囲と完成の長さ
- 手で消した所と、その理由
- 【要確認】の時刻と理由（本名・友人の名前・迷った所）。全部消して赤いリージョンが残らなかった所は、場所を言葉で伝える
- 自動処理の件数（あいづち削除、重なりずらし、音割れで下げた所）
- スクリプトを直したら、その内容と未コミットであること

音割れは、上限に張り付いた状態が 10ms 以上続く所だけを下げる。短い張り付きを「音割れがひどい」と大げさに伝えない。
