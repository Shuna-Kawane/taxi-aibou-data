# taxi-aibou-data

京都・山科まわりのタクシー乗務員向けアプリ「タクシー相棒」が、1日1回読みに行くデータの置き場所です。
ここを直すと、アプリを入れ直さなくても中身が新しくなります。

| ファイル | 中身 |
| --- | --- |
| `spots.json` | 豆知識の地点（近づくとテロップで出る） |
| `events.json` | 行事・混雑・交通規制の日（開催日に予告し、近づくとテロップで出る） |
| `calendar.json` | 祝日と、鉄道が土休日ダイヤになる日（終電の時刻を選ぶため） |
| `restrictions.json` | 時間帯の通行規制（規制中の道に近づくとテロップで出る） |
| `street_labels.json` | 地図に出す通りの名前の位置（京都市の中心〜山科・伏見・醍醐・六地蔵・宇治） |
| `facilities.json` | 地図に出す公共施設（学校・病院・警察・消防・役所・郵便局など） |
| `places.json` | 地図に出す地名（町名）・交差点・池・川の名前 |
| `localroads.json` | 名前の付いた地元の道（「〜道」「〜街道」など）の形。行き先までの道を比べるときの抜け道の候補 |
| `localroads_extra.json` | 地図データにない地元の呼び名の道（妙見道など）を手で足す所。形は `localroads.json` と同じ |
| `lasttrains.json` | 駅に着く最終列車の時刻（終電の30分前から予告）。2026年12月時点の各社の公式の時刻表から。`kind` が `depart` のものは途中駅の発車時刻（到着はその1分ほど前） |

- 豆知識は一般に知られている話をもとに書いています。`checked: false` のものは未確認です。
- 走った記録や抜け道など、個人の記録はここには置きません（アプリを入れた iPhone の中だけにあります）。

## 出どころ
- `restrictions.json`・`street_labels.json`・`facilities.json`・`places.json`・`localroads.json` は OpenStreetMap のデータから `tools/build_osm.py` で作っています（範囲を変えるときは、その中の BBOX を直して動かす）。© OpenStreetMap contributors（ODbL）。現地の標識が優先です。
- 行事の日付・祝日は Claude が調べて入れたもので、`checked: false` のものは未確認です。
