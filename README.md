# drone_power_hub Rev A3

飛行ロボコン向けの低電圧電源・通信ハブです。Raspberry Pi Zero 2 W、下向きの
XIAO ESP32S3 Sense 2台（機体前後）、Kakute H7 Mini、外付け競技LEDを直接配線します。

## ソフトウェア

`software/`に、XIAOの画像オプティカルフローファームウェアと、Pi Zero 2 Wの二眼フロー融合、
MAVLink連携、短時間自己位置推定、HMAC付き群通信、形成制御を収録しています。

- `software/xiao_optical_flow/`: FRONT/REAR別のPlatformIOファームウェア
- `software/pi/`: Pi用Pythonサービス、設定、systemd、テスト、シミュレーション
- `software/protocol/`: XIAO-Pi間32バイト通信仕様
- `software/README.md`: 全体構成、能力、制約、導入順

2台の下向きカメラから得られるのは並進速度とヨー**角速度**であり、絶対方位や絶対位置では
ありません。自己位置は短時間のデッドレコニングなので、長時間の位置誤差を抑えるにはUWB、
AprilTag、既知床面地図、モーションキャプチャ、許可される環境ならGPS等の外部基準が必要です。
群制御のFC setpoint出力は初期状態で無効になっており、シミュレーションと単機ログ検証後に
複数の安全ゲートを明示的に有効化する設計です。

## 現在の判定

- PCB DRC: **短絡0、未配線0、クリアランスエラー0**。
- ERC: エラー0。KiCad標準ライブラリとの差分警告がU1に1件だけあります。
- DRCの残件はシルク重なりと、直接配線用ストレインリリーフ穴がコートヤード内に
  あることを示す外観・組立警告です。電気エラーではありません。
- Rev A3は「まず1台をベンチ試験するための試作候補」です。いきなり飛行に使わず、
  電流制限電源、ダミー負荷、通信試験の順で確認してください。
- 2026-12-11 のレビューと、機体 (HARRIER-H) に載せた CAD での確認は [REVIEW_A3.md](REVIEW_A3.md)。
  発注前に直す点 (F1 の型番、LED を制御する GPIO の選び方、シルク、基板厚) と、小さくする案がある。
  基板の 3D モデルは `3d/drone_power_hub_A3.step` (KiCad 出力)。

## 重要な構成

```text
2S LiHV分岐
  -> F1 5A PTC -> Q4 逆接保護PMOS -> J2 -> 外付け5V UBEC
  -> J3 -> Q5 5V逆流/逆接保護PMOS -> +5V
       -> Raspberry Pi Zero 2 W
       -> D3/D4 SS34 -> XIAO ESP32S3 Sense FRONT/REAR
       -> U1 AZ1117CH2-3.3 -> 3V3補助レール
       -> 外付け赤/青5V抵抗内蔵LEDモジュール

Kakute H7 Mini: この基板から給電しない。VBAT/ESC側から給電し、GNDとUARTだけ接続。
ESC・モータ電流: この基板を絶対に通さない。
```

基板は74 x 48 mm、4層です。In1は主にGND、In2は主に+5Vで、低速制御線の一部だけが
プレーンを横断します。標準発注はFR-4、1.0または1.2 mm厚、外層1 ozを推奨します。
軽さ最優先なら1.0 mm、剛性優先なら1.2 mmを選びます。

## XIAO 2台によるオプティカルフロー

- J6 = `FLOW_FRONT`、J7 = `FLOW_REAR`。両方ともカメラを下向きにします。
- UARTは各XIAOとPiの独立リンク、I2Cは共通補助バス、SYNCは220 ohm直列抵抗経由です。
- 前後カメラの差動フローはヨー角速度の補助観測に使えます。ただし搭載カメラ
  （ロットによりOV2640またはOV3660）はローリング
  シャッターで、XIAO ESP32S3 Sense自体にIMUはありません。これは絶対方位センサではなく、
  高度・並進速度・機体姿勢を補償した上でFCのIMU推定を助けるセンサです。
- 高度はToF/レンジファインダまたはFC推定値を時刻同期して入力してください。床の模様、照明、
  露光、ブレの影響を受けるため、まず静止・純並進・純ヨーのログを別々に取得します。
- 実装時は2台の光軸、画角、前後間距離を測定し、カメラ内部パラメータと取付外部パラメータを
  校正します。単純に2台のフローを引き算するだけでは自己位置になりません。

## 外付け競技LED

J12は抵抗内蔵5V LEDモジュール専用です。R11/R12は0 ohmを実装します。

| J12 | シルク | 接続 |
|---|---|---|
| 1 | R- | 赤モジュールのマイナス |
| 2 | R+ | 赤モジュールのプラス |
| 3 | B+ | 青モジュールのプラス |
| 4 | B- | 青モジュールのマイナス |

- 赤はハードウェア既定ONです。GPIO Highで赤OFF（反転論理）。
- 青は既定OFFです。GPIO Highで青ON。
- LED線も直接はんだ付けし、近くのストレインリリーフ穴へ通して固定します。
- 裸LEDをつないではいけません。裸LEDならR11/R12を電流制限抵抗へ変更します。

## 直接配線の対応

すべてコネクタを載せず、撚線をパッドへ直接はんだ付けします。信号はAWG28--30、5V幹線は
AWG22--24、バッテリー分岐/UBEC入力は実電流に合わせてAWG20--22程度を目安にします。
被覆を剥きすぎず、予備はんだ後に短時間で接合し、線を必ず穴へ通してからパッドへ戻します。

| Ref | 接続 |
|---|---|
| J1 | 2S分岐入力。ESC主電流とは別枝 |
| J2 | UBEC入力へ |
| J3 | UBEC 5V出力から |
| J4 | Pi: 5V x2, GND x2, UART, I2C, LED赤/青制御 |
| J5 | FC: GND, FC_RX, FC_TXのみ。5Vなし |
| J6 | XIAO FRONT: 5V, GND, SDA, SCL, TX, RX, SYNC |
| J7 | XIAO REAR: 5V, GND, SDA, SCL, TX, RX, SYNC |
| J8 | 3V3/5V I2Cセンサ |
| J9/J11 | FRONT/REAR UART補助 |
| J10 | GND, 5V, LED制御, SYNC, ID0/1, 3V3 |
| J12 | 外付け競技LED |

PiとFCのUARTは基板上で論理的にクロス済みです。J5の表示どおり`FC_RX`はFCのRXへ、
`FC_TX`はFCのTXへ接続します。FCと基板のGNDは必ず共有します。

## 自分で最終決定する項目

発注前にまだ決める必要があるのは次です。

1. UBECの具体型番。5.1 V前後、連続4 A以上、Piの瞬間負荷を含めて余裕を持たせる。
2. 基板厚1.0 mmか1.2 mm、および取付方法。
3. Pi/XIAOの実GPIO番号、UART割当、SYNCの送信側、機体ID割当。
4. 高度源、フロー更新周期、タイムスタンプ方式、FCへ渡す推定値の形式。
5. 実際の5V LEDモジュールの電流と極性。R11/R12は抵抗内蔵品なら0 ohm。

MOSFET、抵抗、コンデンサ等の基板部品値はRev A3で確定済みです。代替部品を買う場合は
パッケージ、ピン配列、耐圧、電流、3.3 Vゲート駆動を再確認してください。

## 注文と実装

1. `gerbers/`のZIPを基板メーカーへアップロードし、4層・74 x 48 mm・1.0/1.2 mmを指定。
2. `BOM.csv`を見てDigiKey/Mouser/秋月等から部品を購入。今回は手はんだ実装を推奨。
3. 0805 -> SOT-23/SOT-223/SO-8 -> SMA -> DIP/PTC/電解コンデンサの順で実装。
4. 各電源-GND間の短絡をテスターで確認してから通電。
5. 電流制限を0.2 A程度にして2S側だけ通電し、極性保護後の電圧を確認。
6. UBECを接続し、5Vと3V3を無負荷確認。次にダミー負荷、Pi、XIAO、FC UARTの順。

抵抗やSMD部品は基板製造だけでは付いてきません。自分で買ってはんだ付けするか、PCBA実装を
別途注文します。本基板はTHT、特殊部品、直接配線が多いため、初回は裸基板+手はんだが確実です。

届いた基板の手実装には、図入りの `ASSEMBLY_GUIDE.html` または印刷用
`drone_power_hub_A3_assembly_guide.pdf` を使用してください。Rev A3専用で、37部品の配置、
極性、直接配線、電流制限付き初回通電までを段階別に示しています。

## 概算費用（2026-07時点）

- 4層裸基板5枚: 基板代と配送を合わせて約3,000--8,000円を見込み、アップロード後の見積を優先。
- 基板部品1台分: 約2,500--5,000円。少量通販の最低購入数と送料で上下します。
- Pi Zero 2 W: 約3,500円、XIAO Sense 2台: 約5,300円、UBEC/LED/線材: 約2,000--5,000円。
- FCを既に持っている場合、1機体の新規追加費用は概ね13,000--22,000円。
- Kakute H7 Miniも新規購入する場合は合計概ね25,000--40,000円を見込みます。

価格は変動するため、`PURCHASE_LIST.md`の購入先候補と実注文時の在庫を確認してください。

## 生成と検証

```powershell
& 'C:\Program Files\KiCad\10.0\bin\python.exe' gen_sch.py
& 'C:\Program Files\KiCad\10.0\bin\kicad-cli.exe' sch export netlist `
  --output drone_power_hub.net drone_power_hub.kicad_sch
& 'C:\Program Files\KiCad\10.0\bin\python.exe' gen_pcb.py
& 'C:\Program Files\KiCad\10.0\bin\kicad-cli.exe' sch erc `
  --output erc.rpt drone_power_hub.kicad_sch
& 'C:\Program Files\KiCad\10.0\bin\kicad-cli.exe' pcb drc `
  --output a3-drc.rpt drone_power_hub.kicad_pcb
```

生成スクリプトを再実行するとKiCad上の手編集は上書きされます。
