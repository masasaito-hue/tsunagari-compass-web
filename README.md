# つながりコンパス

上場企業どうしの公開された関係から、紹介ルートと次の候補先を探すページです。運営：Quest Vision株式会社

https://masasaito-hue.github.io/tsunagari-compass-web/

## 更新のしくみ
毎月2日の朝、GitHub が `update.py` を自動で動かします。元サイトのデータが新しければ入れ替え、変わっていなければ確認日だけを更新します。点検（件数の急な変化、氏名の混入、形式の変化など）に落ちたときは何も書き換えず、公開中のページは前のまま残ります。

- `docs/`：公開されるページ（`docs/index.html` は自動で作られるので直接直さない）
- `page.template.html`：画面の型
- `status.json`：前回の確認日と件数

## データ
JP Market Vis（mattyamonaca 氏、https://github.com/mattyamonaca/JP_Market_Vis ）を Quest Vision株式会社が加工しています。`docs/LICENSE-JP_Market_Vis.txt` はデータ元のライセンス（Apache License 2.0）の写しで、このページの画面に適用するものではありません。
