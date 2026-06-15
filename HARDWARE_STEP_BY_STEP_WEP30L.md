# Финальная пошаговая инструкция запуска RTLS на WEP-30L

Фиксированные параметры проекта:

```text
Проект: /home/user/wifi-positioning-system
План: frontend/floorplan.jpg
Размер помещения: 18.10 x 11.74 м
MQTT topic: qtracker_input_mqtt
MQTT login: rtls_user
MQTT password: rtls_password
Основной диапазон: 2.4 GHz
Каналы 2.4 GHz: 1 6 11
Поддержка 5 GHz: 36 40 44 48
```

RTLS-сервер, это компьютер, где запущены Mosquitto, backend и web UI. В настройках WEP-30L указывать LAN IP этого компьютера, например `192.168.1.100`. Не указывать `127.0.0.1`.

## 1. Ставим точки доступа и подключаем их

Рекомендуемая топология:

```text
router -> switch -> RTLS computer
                 -> WEP-30L ap1
                 -> WEP-30L ap2
                 -> WEP-30L ap3
                 -> WEP-30L ap4
                 -> WEP-30L ap5
```

RTLS-компьютер лучше подключить к тому же коммутатору, что и точки.

Рекомендуемое расположение:

| AP | Роль | Стартовые координаты | Где ставим |
|---|---|---:|---|
| `ap1` | active | `3.0, 1.5` | верхняя левая зона |
| `ap2` | active | `16.5, 1.5` | верхняя правая зона |
| `ap3` | active | `16.5, 10.0` | нижняя правая зона |
| `ap4` | active | `2.0, 10.0` | нижняя левая зона |
| `ap5` | passive / serving | `9.0, 6.5` | центр или клиентская AP |

После монтажа записать для каждой точки:

```text
логическое имя: ap1/ap2/ap3/ap4/ap5
IP точки
MAC/BSSID точки
реальные координаты x,y в метрах
```

Если реальные координаты отличаются от стартовых, позже меняем только `AP_COORDS` в `config.py`. План, размеры помещения и MQTT topic не меняем.

## 2. Узнаём IP RTLS-сервера

На RTLS-компьютере:

```bash
hostname -I
ip -br addr
```

Допустим, получили:

```text
192.168.1.100
```

Этот IP используем в настройках всех WEP-30L:

```text
mqtt://192.168.1.100:1883/
```

## 3. Настраиваем Mosquitto на RTLS-сервере

Создать MQTT пользователя:

```bash
sudo mosquitto_passwd -b -c /etc/mosquitto/passwd rtls_user rtls_password
```

Установить конфиг Mosquitto из проекта:

```bash
sudo cp /home/user/wifi-positioning-system/mqtt_broker/mosquitto.conf /etc/mosquitto/conf.d/rtls.conf
sudo systemctl restart mosquitto
sudo systemctl status mosquitto
```

Проверить, что Mosquitto слушает сеть:

```bash
sudo ss -ltnp | grep 1883
```

Нужно увидеть `0.0.0.0:1883` или LAN IP сервера на порту `1883`.

Если включён firewall:

```bash
sudo ufw allow 1883/tcp
sudo ufw allow 8000/tcp
```

Проверить MQTT локально.

Терминал 1:

```bash
mosquitto_sub -h 127.0.0.1 -p 1883 -u rtls_user -P rtls_password -t qtracker_input_mqtt
```

Терминал 2:

```bash
mosquitto_pub -h 127.0.0.1 -p 1883 -u rtls_user -P rtls_password -t qtracker_input_mqtt -m '{"ap_id":"ap1","device_mac":"aa:bb:cc:dd:ee:ff","rssi":-55}'
```

Сообщение должно появиться в терминале 1.

## 4. Подключаемся к WEP-30L и настраиваем каждую ТД

На `ap1-ap4` включаем active radar на 2.4 GHz:

```text
set radar radar-scheme position
set radar radar-service-url mqtt://192.168.1.100:1883/
set radar mqtt-username rtls_user
set radar mqtt-password rtls_password
set radar mqtt-topic qtracker_input_mqtt
set radar scan-interface wlan_2g
set radar send-interval 1
set radar mgmt-probe on
set radar mgmt-assoc on
set radar data on
set radar radar-mode active
set radar scan-channel-list-2g "1 6 11"
set radar scan-min-signal -81
set cluster clustered 0
set ntp interval 60
set radar radar-service up
```

Заменить `192.168.1.100` на реальный IP RTLS-сервера.

На `ap5` включаем passive mode:

```text
set radar radar-scheme position
set radar radar-service-url mqtt://192.168.1.100:1883/
set radar mqtt-username rtls_user
set radar mqtt-password rtls_password
set radar mqtt-topic qtracker_input_mqtt
set radar radar-mode passive
set radar send-interval 1
set radar radar-service up
```

Для первого запуска клиентский SSID делаем на 2.4 GHz. Если нужно работать в 5 GHz, для active AP используем:

```text
set radar scan-interface wlan_5g
set radar scan-channel-list-5g "36 40 44 48"
```

Тогда клиентский SSID тоже должен быть на 5 GHz.

## 5. Проверяем, что точки шлют MQTT

На RTLS-сервере:

```bash
mosquitto_sub -h 127.0.0.1 -p 1883 -u rtls_user -P rtls_password -t qtracker_input_mqtt -v
```

После включения radar service должны идти сообщения от WEP-30L.

Если сообщений нет, проверить:

```text
IP RTLS-сервера в настройках AP
порт 1883
логин rtls_user
пароль rtls_password
topic qtracker_input_mqtt
firewall
сетевую доступность AP -> RTLS-сервер
```

## 6. Настраиваем реальные координаты AP в проекте

Открыть конфиг:

```bash
cd /home/user/wifi-positioning-system
nano config.py
```

В `AP_COORDS` указать реальные идентификаторы AP и реальные координаты.

Пример:

```python
AP_COORDS = {
    "ap1": AccessPointConfig(x=3.0, y=1.5, mode="active"),
    "ap2": AccessPointConfig(x=16.5, y=1.5, mode="active"),
    "ap3": AccessPointConfig(x=16.5, y=10.0, mode="active"),
    "ap4": AccessPointConfig(x=2.0, y=10.0, mode="active"),
    "ap5": AccessPointConfig(x=9.0, y=6.5, mode="passive"),
}
```

Если WEP-30L в payload присылают не `ap1`, а MAC/BSSID, ключи должны быть MAC/BSSID из payload.

Не менять:

```text
ROOM_WIDTH_M = 18.10
ROOM_HEIGHT_M = 11.74
MQTT_TOPIC = "qtracker_input_mqtt"
```

## 7. Запускаем backend

```bash
cd /home/user/wifi-positioning-system
source .venv/bin/activate
PYTHONPATH=. uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000
```

Проверить статус:

```bash
curl http://localhost:8000/api/status
```

Нормально:

```text
broker_connected: true
active_aps: online у точек, которые шлют данные
```

## 8. Записываем первый реальный payload

На первом запуске обязательно пишем capture:

```bash
cd /home/user/wifi-positioning-system
source .venv/bin/activate
PYTHONPATH=. python3 tools/capture.py -o data/first_real_run.ndjson
```

Этот файл нужен, чтобы проверить реальный payload WEP-30L, AP identifiers, MAC клиентов и RSSI.

## 9. Подключаем телефон и начинаем трекинг

1. Подключить телефон к клиентскому SSID.
2. Для первого запуска использовать 2.4 GHz.
3. Разблокировать телефон и создать сетевую активность.
4. Открыть web UI:

```text
http://192.168.1.100:8000
```

Заменить IP на реальный IP RTLS-сервера.

Проверить позиции:

```bash
curl http://localhost:8000/api/positions
```

Если всё хорошо, на карте появится синяя точка клиента.

## 10. Калибруем каждую ТД

Калибровка нужна для точности. Для каждой active AP желательно снять RSSI на известных расстояниях: `1 м`, `3 м`, `5 м`, `10 м`.

Пример для `ap1`:

1. Встать с телефоном на 1 метр от `ap1`.
2. Стоять 30-60 секунд.
3. Записать файл:

```bash
cd /home/user/wifi-positioning-system
source .venv/bin/activate
PYTHONPATH=. python3 tools/capture.py -o data/cal_ap1_1m.ndjson
```

Повторить для 3, 5, 10 метров:

```bash
PYTHONPATH=. python3 tools/capture.py -o data/cal_ap1_3m.ndjson
PYTHONPATH=. python3 tools/capture.py -o data/cal_ap1_5m.ndjson
PYTHONPATH=. python3 tools/capture.py -o data/cal_ap1_10m.ndjson
```

Подобрать параметры:

```bash
PYTHONPATH=. python3 tools/fit_pathloss.py \
  --ap ap1 \
  --client aa:bb:cc:dd:ee:ff \
  --sample data/cal_ap1_1m.ndjson:1 \
  --sample data/cal_ap1_3m.ndjson:3 \
  --sample data/cal_ap1_5m.ndjson:5 \
  --sample data/cal_ap1_10m.ndjson:10
```

Если MAC клиента неизвестен, убрать `--client`.

Скрипт выдаст:

```text
TX_POWER_DBM = ...
PATH_LOSS_N = ...
```

Эти значения внести в `config.py` и перезапустить backend.

Ориентиры:

```text
PATH_LOSS_N 2.0-2.5: открытое пространство
PATH_LOSS_N 3.0-4.0: офис, стены, бетон, мебель
```

## 11. Проверяем качество трекинга

Пройти с телефоном по известным точкам помещения:

```text
около ap1
центр помещения
около ap2
около ap3
около ap4
```

На каждой точке стоять 20-30 секунд и смотреть, куда ставится синяя точка на карте.

Если ошибка большая:

```text
проверить координаты AP в config.py
проверить, что AP IDs совпадают с payload
проверить TX_POWER_DBM и PATH_LOSS_N
увеличить RSSI_WINDOW_SEC, если точка сильно прыгает
изменить EMA_ALPHA, если нужно больше/меньше сглаживания
```

## 12. Если не работает

Проверить MQTT:

```bash
mosquitto_sub -h 127.0.0.1 -p 1883 -u rtls_user -P rtls_password -t qtracker_input_mqtt -C 5
```

Проверить backend:

```bash
curl http://localhost:8000/api/status
curl http://localhost:8000/api/positions
```

Диагностика:

| Симптом | Причина |
|---|---|
| MQTT сообщений нет | AP не подключается к broker, ошибка IP/порт/auth/topic/firewall |
| `broker_connected=false` | backend не подключился к Mosquitto |
| `clients_tracked=0`, но MQTT есть | parser не понял payload WEP-30L |
| `clients_tracked>0`, `positions_cached=0` | клиент виден меньше чем на 3 AP или AP IDs не совпадают с `AP_COORDS` |
| точка есть, но неточная | нужна калибровка RSSI и проверка координат AP |
