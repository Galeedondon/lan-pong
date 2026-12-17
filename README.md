# LAN Pong

**把桌面變成第一人稱球桌，與朋友三分定勝負。**

Ubuntu 上的獨立桌面球拍遊戲。輸入朋友 IP 發出挑戰，對方接受後，球桌與手持球拍浮在桌面。你的球拍在下方、對手在上方，滑鼠左右移動、按左鍵抓準時機揮擊。

![第一人稱遊戲渲染預覽](docs/images/game-ready.png)

> 遊戲畫面由正式遊戲使用的同一套 Cairo 繪圖程式渲染；以下介面截圖使用示範資料。

## 示範畫面

### 發出挑戰／本機陪練

![LAN Pong 本機操作介面](docs/images/interface.jpg)

### 揮拍與擊球

![擊球姿勢渲染預覽](docs/images/game-swing.png)

手持球拍使用四個寫實姿勢：準備、引拍、擊球、收拍。球採用本機桌球圖片，依照距離縮放。

## 遊戲規則與功能

- 先得 **3 分**獲勝，漏接讓對手得分。
- 滑鼠左右移動控制站位；按**左鍵**揮拍。
- 光移動到位置不會自動接球：要在球到面前時揮拍；太早揮、沒揮或位置不對都會漏接。
- 有短暫揮拍有效期與冷卻時間；接近接球時顯示 `CLICK!` 提示。
- 電腦陪練採相同擊球時機規則，可單機遊玩。
- 對方收到挑戰可接受／拒絕；邀請 30 秒逾時。
- 主持端統一計算球與得分，經 UDP 同步球拍與遊戲狀態。
- 五秒斷線自動結束，**Esc** 或右上角 **EXIT** 可離開。
- 與 [LAN Chat](https://github.com/Galeedondon/lan-chat) 使用不同服務與連接埠；可單獨安裝。

球路採簡化 Pong 規則並使用透視投影，保留側邊反彈；目前不模擬旋轉與完整的桌球落桌判定。

## 環境需求

- Ubuntu 桌面、X11／Xorg 工作階段；Wayland 尚未驗證。
- Python 3.10+、GTK 3、Cairo。
- 雙人模式需要兩台可互通的區網電腦；本機陪練不會連線到配對對象。

兩台電腦都安裝：

```bash
sudo apt update
sudo apt install git python3 python3-gi python3-cairo python3-gi-cairo \
  gir1.2-gtk-3.0 xdg-utils
```

## 安裝

```bash
git clone https://github.com/Galeedondon/lan-pong.git
cd lan-pong
```

先在其中一台產生共同密鑰，透過信任的管道私下交給對方，兩邊安裝時輸入**同一組**：

```bash
python3 -c 'import secrets; print(secrets.token_urlsafe(32))'
```

IP 為範例，請換成真實位址（可用 `hostname -I` 查看）。

**電腦 A：**

```bash
python3 install.py --local-ip 192.168.1.10 --peer-ip 192.168.1.11 --name Alice
```

**電腦 B：**

```bash
python3 install.py --local-ip 192.168.1.11 --peer-ip 192.168.1.10 --name Bob
```

依提示輸入至少 16 字元的共同密鑰。請以一般桌面使用者執行，**不要用 sudo 執行 `install.py`**。安裝只啟動背景服務，不會自動發出邀請或開啟遊戲視窗，也不需要先安裝 LAN Chat。

準備好後開啟：**http://localhost:8770/**

也可用 `--key-file /path/to/key.txt` 從本機檔案讀取密鑰，或 `--no-start` 只安裝檔案。請保管密鑰，不要提交到 Git。

## 開始遊戲

### 朋友對打

1. 兩邊使用相同版本並啟動背景服務。
2. 你輸入朋友 IP，按「發出挑戰」。
3. 對方在桌面邀請視窗或自己的本機網頁接受。
4. 倒數後開始，滑鼠左右移動、左鍵揮拍。
5. 三分獲勝後顯示結果，視窗自動關閉。隨時可按 Esc 離開。

每台都會以自己的視角顯示「我在下、對手在上」，不同螢幕尺寸使用同一組正規化球路座標。舊版沒有揮拍時機的對手會在版本檢查時被拒絕，需兩邊一起更新。

### 本機陪練

按「第一人稱陪練」即可，不會發送任何邀請或遊戲封包給朋友。上方電腦對手會移動與揮拍，自己的球拍仍在畫面下方。

## 連接埠與設定

| 用途 | 位址／連接埠 |
| --- | --- |
| 本機操作頁 | `127.0.0.1:8770` TCP |
| 挑戰與接受 | 設定的本機 LAN IP，TCP `8771` |
| 遊戲同步 | 設定的本機 LAN IP，UDP `8772` |
| 配對設定 | `~/.config/lan-pong/config.json` |
| 程式與素材 | `~/.local/share/lan-pong/v1/` |

如果 UFW 已啟用，電腦 A 可限制只允許配對端（B 請互換 IP）：

```bash
sudo ufw allow from 192.168.1.11 to any port 8771 proto tcp
sudo ufw allow from 192.168.1.11 to any port 8772 proto udp
```

只允許已設定的配對 IP，封包使用 HMAC 與時間／序號檢查；封包本身未加密。設定檔只允許擁有者讀寫，不會暴露在網頁。遊戲不保存歷史紀錄。

## 更新與管理

```bash
git pull
python3 install.py
systemctl --user status lan-pong.service
journalctl --user -u lan-pong.service -n 50 --no-pager
```

再次安裝保留原本設定，可傳入參數更新 IP、名稱或密鑰檔。停止服務與自動啟動：

```bash
systemctl --user disable --now lan-pong.service
```

## 開發與測試

```bash
python3 -m unittest discover -s . -p 'test_*.py'
```

測試涵蓋三分勝負、牆面反彈、站位界限、有效揮拍、過早揮拍／未揮拍漏接、冷卻與封包簽章。測試不會開啟任何桌面視窗，也不會操作另一台電腦。

主要檔案：`engine.py` 為規則、`view.py` 為第一人稱繪圖、`protocol.py` 為簽章封包，`pong.py` 整合桌面與連線。

離線介面展示：

```bash
python3 -m http.server 8891 --bind 127.0.0.1
# http://localhost:8891/docs/interface-demo.html
```

## 授權與素材

程式碼採 MIT。桌球圖片來自 Openclipart 的 kattekrab，手持球拍為原創生成素材；完整來源與授權見 [THIRD_PARTY.md](THIRD_PARTY.md) 及 [assets/CREDITS.md](assets/CREDITS.md)。
