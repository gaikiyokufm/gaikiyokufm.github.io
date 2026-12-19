# カット編集の下ごしらえ（Claude が Logic のプロジェクトを作る）

各自のローカル録音から、無音で細切れにしたリージョンをトラック1（ヒデ）・2（星川さん）に並べた
`.logicx` を作る。ユーザーはそれを Logic で開いて仕上げる。79話で初めて使った。

## 素材

`audio/material/` に（git 管理外）

- `{N}_hide.wav` `{N}_hoshi.wav` 各自のローカル録音（48kHz 16bit モノラル）
- `{N}_mix.wav` 同期用の通話の録音（最終音源には使わない）

途中のデータはすべて `audio/material/{N}_cut/` に置く。

## 流れ

```sh
make cut-prep EP=80   # 同期・文字起こし・区切り（30分ほどかかる）
#  → Claude が {N}_cut/read.txt と hints.txt を読み、{N}_cut/decisions.json を書く
make cut EP=80        # カット案を作り audio/material/80.logicx を書き出す
#  → ユーザーが Logic で仕上げる
make cut-diff EP=80   # 案と完成版を比べる（{N}_cut/diff.txt）。次の回の判断基準を直す材料
```

| スクリプト | すること | 出力（`{N}_cut/`） |
|---|---|---|
| `sync.py N` | 星川さんの録音と mix のずれを区間ごとに測る（音飛びでずれが変わる） | `sync.txt` |
| `transcribe.py N` | 両トラックを whisper large で単語の時刻つきで文字起こし | `tr/hide.json` `tr/hoshi.json` |
| `units.py N` | 無音で区切ったユニットに mix 時刻と文字を付ける | `units.json` `read.txt` `hints.txt` `act.npz`、空の `decisions.json` |
| `build.py N` | あいづち・雑音・息を消し、無音を詰め、重なりをずらし、音が割れている所だけ下げる | `placed.json` `dropped.json` `report.txt` |
| `genlogic.py N` | `placed.json` から `.logicx` を直接作る。【要確認】赤、【話題】緑、ずらしたリージョンと音割れで下げたリージョンにも色 | `audio/material/{N}.logicx` |
| `aaf.py N` | 保険の AAF（色は付かない） | `audio/material/{N}_cut.aaf` |
| `diff.py N 完成.logicx` | 案と完成版の違い | `final.json` `diff.txt` |
| `extend.py` | 案を作り直したとき、ユーザーが編集中のファイルの複製に、伸びた端だけを足す | |

`breath.py`（息・鼻すすりの検出）、`loud.py`（音割れの検出）、`lagscan.py`、`logicread.py`（`.logicx` の読み書き）、`common.py` は部品。

## decisions.json

Claude が `read.txt`（`id mix時刻 話者 文字`）を読んで書く。時刻は mix の秒、id は `units.json` の id。例は `decisions.example.json`（79話）。

| キー | 中身 |
|---|---|
| `show` | `[始まり, 終わり]` 本編の範囲。終わりは「ありがとうございました」「お疲れ様です」まで |
| `cut` | `[[a, b], ...]` まるごと切る範囲 |
| `drop` | `[id, ...]` 手で消すユニット（言い直しの言いかけ、本名、中身のないつぶやき） |
| `keep` | `[id, ...]` 自動で消されても残すユニット |
| `topics` | `[[時刻, 題], ...]` 話題の頭。リージョン名が【話題】になり緑 |
| `check` | `[[a, b, 理由], ...]`（4つ目に `'hide'`/`'hoshi'` も可）迷った所。【要確認】で赤 |
| `trim` | `{id: [新しい始まり or null, 新しい終わり or null]}` ユニットの端を詰める |

`hints.txt` は言い直しの候補（同じ話者が数秒以内に同じ語句を繰り返している所）。ただの繰り返しも多いので、読んで判断する。

## base.logicx

`genlogic.py` の土台。template.logicx に小さな AAF を読み込み、トラック1・2へ移して Logic で保存したお手本から作った、
リージョン1つずつの最小のプロジェクト（音声は入っていない）。`genlogic.py` はこの中の音声ファイル登録・リージョン・
アレンジの並びだけを差し替える。template のプラグインやミキサーの設定を変えたら作り直す:

1. template.logicx の複製に、短い AAF（`aaf.py` で作れる）を読み込み、リージョンをトラック1・2へ移して保存する
2. それを `--ref` にして、リージョン1つずつの placed で `genlogic.py` を実行し、できたものから音声を除いて `base.logicx` にする
