# HexGrid

六角形の頂点6つと中心をつなぐ12本の線（外周6本＋中心から6本）だけで描く文字。

| ファイル | 中身 |
|---|---|
| `preview.html` | 文字を打って、線の太さ・文字間・色を調整し、SVG / PNG で書き出すツール（単体で動く） |
| `svg/` | 1文字ずつのSVG。線（stroke）のままなので太さを後から変えられる |
| `svg-outline/` | 同じ文字を塗り（アウトライン）にしたもの。ロゴ、カッティング、刺繍などに |
| `fonts/` | HexGrid Light / Regular / Bold（`.ttf` はPCにインストール用、`.woff2` はWeb用） |
| `specimen.svg` | 全文字の一覧（ガイドの六角形つき） |

収録文字: `A–Z`（小文字を打っても大文字の形）、`0–9`、`. , : ; ! ? ' " - + / ( )`

## 文字の形を変える

`build.py` の `GLYPHS` に、どの点からどの点へ線を引くかが書いてあります。

```
      T
  UL     UR
      C
  LL     LR
      B
```

`"LL-UL-T-UR-LR UL-C-UR"` のように `-` でつなぐと一筆の線、スペースで区切ると別の線、`@B` は B の位置の点です。
書き換えたら `python3 build.py` で全部作り直されます（`pip install fonttools skia-pathops brotli` が必要）。
