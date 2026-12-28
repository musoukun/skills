# お手本の画像を用意する

**場面**: ユーザーが文章で見た目を言い、画像が無いとき。正面の顔が写っていないとき。横顔や後ろ姿も合わせたいとき。
**目的**: お手本があると、3D のずれを数字で測れる。

## 先にユーザーに聞くこと

お手本を AI に描かせる許可は、SKILL.md の手順 0 で取る。
ユーザーが断ったら、ユーザーに画像を用意してもらうか、文章をもとに作る。文章をもとに作るときは、`$SK/scripts/new.sh $P person` で作業フォルダを作り、`$SK/scripts/blender.sh $P --out $P/out/now.png --res .5 --spp 24` で撮り、文章に書かれた特徴を 1 つずつ絵で確かめる。お手本が無いので比較の絵はできない。渡すのは `final.sh` が作る `out/final.png` にする。物のときは、写る範囲を `$P/frame.json` に手で書く。例: `{"w_cm":20,"h_cm":20,"cx":0,"cz":5,"out":[1664,1664],"kind":"object","elev":10}`

## Codex に描かせる

`codex` が入っていれば、次の命令で描かせる。1 枚に 1 分ほどかかる。下の文を `画像のフォルダ/prompt.txt` に書いてから実行する。

```bash
codex exec --skip-git-repo-check -s workspace-write -C 画像のフォルダ -c model_reasoning_effort=low - < 画像のフォルダ/prompt.txt
```

`codex` が無いときは、下の文をユーザーに渡し、ふだん使っている画像生成のサービスで作ってもらう。

### 正面の人物

```text
Use your image generation tool to create ONE portrait image (1024x1536) and save it in the current directory as front.png. Do not write code to draw it. Do nothing else.
Photorealistic studio photo of one single fictional adult who does not resemble any real or famous person. Exact front view, head and shoulders, centered, eye-level camera, 85mm lens, neutral relaxed face, mouth closed.
〔年齢、顔立ち、肌、目、眉、髪、ひげ、服を、依頼の文から英語で書く〕
〔光と背景を書く。例: plain light grey wall, soft even light〕 No text, no labels.
```

### 三面図（人物では必ず使う）

正面の絵ができてから、その絵を見本として渡して、同じ人を描かせる。`start.sh` は三面図を 3 等分して、左を正面、右を左向きの真横として使うので、並びもこのとおりに頼む。

髪で額や耳が隠れている人は、〔髪〕に帽子の文を書く。髪に隠れた肌と耳を、この絵から写すため。
- 髪で額や耳が隠れている人: `The person wears a tight smooth skin-tone wig cap, so the whole head shape, hairline area, ears, jaw and neck are fully visible. No hair visible.`
- 短い髪の人: `Same hair.` に続けて、髪型を英語で書く

```text
Use your image generation tool with the attached image as the reference to create ONE landscape image (1536x1024) and save it in the current directory as turnaround.png. Do not write code to draw it. Do nothing else.

Draw a character reference turnaround sheet of exactly the same person as in the attached image: same face, same age, same wrinkles, same nose shape, same ears, same clothes. 〔髪〕 Three views side by side, evenly spaced, all at exactly the same scale, with the eyes, nose base, mouth and chin aligned on the same horizontal lines: LEFT = exact front view, CENTER = three-quarter view turned 45 degrees to the left, RIGHT = exact 90 degree profile facing left. Head and shoulders, orthographic long-lens look with no perspective distortion, neutral face, mouth closed, plain light grey background, soft even light. No text, no labels, no lines.
```

```bash
codex exec --skip-git-repo-check -s workspace-write -C 画像のフォルダ -c model_reasoning_effort=low --image=正面の絵の絶対パス - < 文を書いたファイル
```

お手本の人が架空なら、文の最初に `The person in the attached image is a fictional AI-generated character.` と足す。

### 物

```text
Use your image generation tool to create ONE square image (1024x1024) and save it in the current directory as object.png. Do not write code to draw it. Do nothing else.
Photorealistic product photo of 〔物を英語で書く〕. Exact side view, the whole object visible with margin, plain light grey background, soft studio light from the upper left. No text.
```

## 使う前に確かめること

- 絵に崩れが無いかを見る。左右で形の違う耳や、つながっていない取っ手があれば、描き直させる。
- 三面図では、左の正面と右の真横で、目、鼻の下、口、あごの高さがそろっているかを見る。そろっていなければ描き直させる。横顔の縮尺を、この高さから決めるため。
- 三面図の人が、正面の絵と同じ人に見えるかを見る。鼻の高さやあごの形が違うと、違う横顔に合わせてしまう。
