---
name: touhou-vocal
description: 東方の原曲のメロディに日本語の歌詞を載せたボーカルアレンジを、ACE Music v1 Flash で Mac のローカルに生成し、FLAC・MP3・ABC 楽譜と、原曲の旋律にどれだけ沿ったかの照合結果を返す。「〇〇をボーカルアレンジして」「東方 Vocal を作って」「〇〇の原曲に歌を載せて」と頼まれたときに使う。
---

# 東方ボーカルアレンジ（ACE Music v1 Flash）

原曲を SheetSage2 で楽譜に書き起こし、歌もの 4/4 の構成に組み直して、その楽譜・歌詞・説明文から ACE Music で歌と伴奏を作る。Apple Silicon の Mac で動かす。スクリプトは `scripts/`、実例は `examples/green-eyed/`（緑眼のジェラシー）。

## 1. 環境を用意する

```sh
bash .claude/skills/touhou-vocal/scripts/setup.sh
```

- 本体・Python 環境・モデル（10 GiB）・SheetSage2（2.7 GB、重みは CC BY-NC 4.0）を `ACE_ROOT`（既定 `~/projects/ace-music-flash-local`）に入れる。設定と曲ライブラリも `XDG_CONFIG_HOME` / `XDG_DATA_HOME` で `ACE_ROOT` の中に閉じる
- 再実行すると済んだ手順は飛ばす。最後の `acemusic hardware` で GPU とメモリを確かめる

## 2. 原曲を取得して書き起こす

- 原曲の取得は `.agents/skills/arrange-lofi/SKILL.md` の「原曲を探す」に従う（公式の Topic 配信を選び、一時ディレクトリに取る）
- `bash .claude/skills/touhou-vocal/scripts/transcribe.sh <音源> <作業dir>/original`（4分の曲に約3分）
- `original/score.abc` の Ins 声部に旋律、Vocal 声部の `"..."` にコード名が入る。`key.lab`・`beat.lab`・`structure.lab` で調・テンポ・区切りを確かめる
- ゲーム BGM はループする。2周目は小節線がずれて書き起こされることがあるので、1周目だけを素材にする
- 主題の出だしを `src/pieces/<slug>.ts` など既存の採譜と突き合わせ、書き起こしの音高を確かめる

## 3. 歌ものの楽譜に組み直す

`examples/green-eyed/build.py` を写して曲ごとのスクリプトを書く。書き起こしの小節を `(コード, 音符)` で写し、`scripts/abc44.py` の `bars` / `score` で組む。

- 3/4 の原曲は `bars` が各小節を 3+3+2 のリズムで 4/4 の1小節に引き伸ばす（4/4 の原曲は `meter=4`）
- 構成は intro（楽器が主題）→ verse → pre-chorus → chorus → interlude → verse → pre-chorus → chorus → outro。区間名は `% verse` などモデルが自分で書く楽譜と同じ語にする
- 歌パートの音域を、モデルが自分で書く歌パートに合わせる: 中心 G5、下側 10% が B4〜D5、上側 10% が E6 前後（ABC の `c` が C5）。原曲の主題は2オクターブに広がることが多いので、区間ごとに `bars(..., ±12)` でオクターブを動かす
- 歌わない区間は Vocal 行にコード名と `z16`、歌う区間は Ins 行を `Z4|` にする（`section` がそうする）
- 組んだ楽譜の音域は `python3 .claude/skills/touhou-vocal/scripts/abc44.py <arrangement.abc>` で声部ごとに出る

## 4. 歌詞と説明文を書いて生成する

- `<prompt dir>/caption.txt`: 英語でジャンル・声・楽器・雰囲気。説明文は曲の設計の段階で書き換えられ、細部（イントロの楽器や長調・短調）が落ちることがある。確実にしたい要素は歌詞のタグか楽譜で指定する
- `<prompt dir>/lyrics.txt`: `[Verse 1 - 編成のメモ]` のタグ付きで、区間ごとに楽譜の音符の数に合わせて1行の音数を決める（4小節に9音なら9音前後の行）。繰り返すサビは毎回書く。楽器だけの区間はタグだけ置く
- 生成:

```sh
bash .claude/skills/touhou-vocal/scripts/generate.sh streaming --prompt <prompt dir> --out <出力dir> \
  --score <arrangement.abc> --duration <楽譜の秒数> --seed <N> --title "<曲名>"
```

- 楽譜を渡すと、テンポ・調・拍子は楽譜から決まる。楽譜なしで作るときは `--bpm` で固定する（CLI の `acemusic run` には BPM の指定が無いので、generate.py は HTTP API で送る）
- streaming は書いている途中から音を作る。M5 Pro（48GB）では 90〜155 秒の曲が RTF 0.43〜0.62、最初の音声が 10〜25 秒、メモリ約 12 GiB。メモリを空けたいときは `staged`（約 7.4 GiB）
- 出力: `<出力dir>/<dir名>.flac` / `.mp3` / `.abc`、`metrics.json`（ロード時間・最初の音声・RTF・ピークメモリ・Swap）。サービスは動いたままで、Web UI（http://127.0.0.1:23765 ）のライブラリにも入る

## 5. 原曲に沿ったかを確かめる

```sh
bash .claude/skills/touhou-vocal/scripts/transcribe.sh <出力dir>/<dir名>.flac <作業dir>/check
python3 .claude/skills/touhou-vocal/scripts/compare.py <arrangement.abc> <作業dir>/check
python3 .claude/skills/touhou-vocal/scripts/tempo.py <出力dir>/<dir名>.flac   # ACE_ROOT/repo/.venv/bin/python で実行
```

- `compare.py` は楽譜の音が書き起こしで鳴っている割合を、歌と楽器・区間ごとに出し、音を1〜7半音ずらした偶然の水準と並べる。緑眼のジェラシーでは歌 67%・イントロの主題 37/38 音・偶然は最大 14%
- 歌詞は mlx-whisper で聞き取る。最初の30秒は「作詞・作曲・編曲 初音ミク」などの定型文になりやすいので `--condition-on-previous-text False` を付ける。30秒より短い切り出しは聞き取れない

```sh
HF_HOME=<一時dir>/hf uvx --from mlx-whisper==0.4.3 mlx_whisper <flac> --model mlx-community/whisper-large-v3-turbo \
  --language ja --condition-on-previous-text False --output-dir <一時dir> --output-format txt
```

- 聞き取れなかった区間は、`<作業dir>/check/melody_vocal.lab` で歌の音符がその区間にあるかを数え、歌詞が聞こえるかの試聴をユーザーに頼む
- 報告には原曲の出典 URL、組み直した構成、照合の数字、出力ファイルと Web UI の曲名を書く

## Web UI

`bash .claude/skills/touhou-vocal/scripts/webui.sh [streaming|staged]` で起動、`webui.sh stop` でモデルのメモリを解放する。
