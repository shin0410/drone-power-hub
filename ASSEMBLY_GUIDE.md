# drone_power_hub A3 組立説明書

図入りの本編は次のファイルです。

- ブラウザ版: [`ASSEMBLY_GUIDE.html`](ASSEMBLY_GUIDE.html)
- 印刷用PDF: [`drone_power_hub_A3_assembly_guide.pdf`](drone_power_hub_A3_assembly_guide.pdf)

基板中央に `drone_power_hub A3` と印刷されていることを確認してから使用してください。
すべての実装部品は表面側です。図は `2S IN` が左、外付けLED端子が右、基板の文字が
普通に読める向きです。

## 最重要の向き

| 部品 | 向き |
|---|---|
| Q1/Q2/Q3 AO3400A | 2本脚が左、1本脚が右。pin 1は左上の三角側 |
| Q4 AO4407A | 実チップのpin 1マークが右上 |
| Q5 AO4407A | 実チップのpin 1マークが左下 |
| U1 AZ1117 | 大きい放熱タブが左、pin 1は右下 |
| D2/D5 | 部品のCathode帯が左 |
| D3/D4 | 部品のCathode帯が右 |
| C1/C3 | 長いプラス脚が左の `+` 印 |
| LED1 | 短い脚・平らな側が上の四角パッド `−` |
| SW1 | pin 1印が左上の四角パッド |

向きが読めない部品、代替型番、5V-GND間の導通ブザー鳴りっぱなしがある場合は通電せず、
基板と部品袋の写真を確認してください。

## 初回通電

1. Pi、XIAO、FC、2S、LEDモジュールを外す。
2. 安定化電源を5.0 V、電流制限0.20 Aにする。
3. J3左の四角パッドへ5V、右の丸パッドへGNDを接続。
4. TP2が4.8～5.2 V、TP3が3.2～3.4 Vであることを確認。
5. 電流制限、異臭、煙、異常発熱があれば即座に電源を切る。

配置図は `assembly_assets/` にあります。PCBレイアウトを変更した場合は、KiCadの部品位置CSVを
更新してから `python3 make_assembly_guide.py` を実行します。
