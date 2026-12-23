---
name: post-process
description: gaikiyoku.fm の後処理。ユーザーが Logic で仕上げて書き出した {N}-edited.wav から、Auphonic・mp3・文字起こし・メタデータ・X 投稿文の確認までを行い、カット案との差分から判断基準を更新する。
argument-hint: <エピソード番号>
---

# 後処理（仕上げた音源を配信できる形にする）

ユーザーが `/draft-edit` の `.logicx` を Logic で仕上げ、`audio/material/{N}-edited.wav` に書き出した後に行う。

## 守ること

- `_posts` には触らない（投稿ファイルはユーザーが作る）。コミットはユーザーに言われたときだけ。
- 元の録音や `{N}.logicx` は書き換えない。

## 1. 音源

```sh
make level ARG=audio/material/{N}-edited.wav            # Auphonic（-16 LUFS）→ {N}-edited-auphonic.wav
make mp3 ARG=audio/material/{N}-edited-auphonic.wav     # → audio/gaikiyokufm-{0N}.mp3
make whisper                                            # large。バックグラウンドで回す
```

`make mp3` は次の番号（NEXT_EP_NUM）で書き出すので、出来たファイル名が今回の番号か確かめる。

## 2. 振り返り（whisper の待ち時間にやる）

```sh
make cut-diff EP={N}   # → audio/material/{N}_cut/diff.txt
```

`diff.txt` を読み、ユーザーがカット案から何を変えたかをまとめる:

- 戻した音（Claude が消しすぎた所）
- 追加で消した音（あいづち、言いかけ、脱線、名前）
- 間をどれだけ詰めたか
- 【要確認】の行方（本名を残したか消したか）

学んだことを Claude のメモリの `editing-criteria.md` に「{N}話の完成版との差」として追記する。

## 3. メタデータと投稿文

whisper が終わったら `/add-metadata {N}` を実行する（タイトル、チャプター、概要、関連リンク）。
続けて `make x-check` で X の投稿文が 280 文字以内か確かめる。超えていたら概要の項目を削る案を出す。

## 4. 報告

ユーザーに日本語で報告する: 作ったファイル、タイトル・概要・チャプター、関連リンク（`/add-metadata` の形式どおり）、
X の文字数、cut-diff で分かったこと、未コミットのもの。
