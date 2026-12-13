# Страны выхода и DNS-маршруты (1.44.2.43)

## Выбор страны в генераторе AWG (только Custom AWG)

Каталог стран — `temp/warp-countries.json`, правится из «Профили → Custom AWG →
Настройки… → Страна выхода → Править…». Запись: `id`, `title`, `host`, `port`,
`iso`, `note`; без ключей и абсолютных путей. `id="any"` — «Любая», точку входа
ищет обычный сканер Cloudflare.

- Выбор страны подставляет её `host`/`port` в точку входа и переводит генератор
  в режим «Вручную»; «Любая» возвращает «Авто (скан)».
- После успешной проверки профиля генератор снимает выход туннеля
  (`http://ip-api.com/json` через временный SOCKS) и пишет `observed_ip`/
  `observed_loc` в `temp/warp-custom-meta.json` и в итог генерации.
- Свои серверы в каталоге — хозяина; для них в конфиге нужен их `PublicKey`
  пира, поэтому каталог лишь подставляет точку входа, а ключ остаётся от
  зарегистрированной личности Cloudflare.

Модули: `resources/nova_warp_countries.py`, `resources/nova_warp_custom_settings.py`
(`country`), `resources/nova_warp_generator.py` (`_socks5_exit_info`, `_probe_exit`,
`load_custom_meta`), UI — `CustomWarpSettings` и `WarpCountriesEditor`
(`resources/nova_profiles_ui.py`).

## Раздел «DNS» в окне «Профили»

Каталог резолверов — `resources/nova_dns_catalog.py`: публичные (Cloudflare,
Google, Quad9, dns-ai) и антиблок (malw, bezmezhau, geohide, geodema, mafioznik,
comss). Проверка — реальный UDP A-запрос через `nova_dns_probe.query`
(«✓ 39 мс» / «✗ нет ответа»), свой резолвер тоже проверяется.

Назначение хранится в `temp/dns-routes.json`: `default` + `routes` по доменным
группам PAC (`ru`, `eu`, `ai_apps`, `youtube`, `telegram`, `whatsapp`, `discord`,
`exclude`, `browser`). Применение — `setup_nrpt_dns_unblock` в `nova.pyw`:
выбранный резолвер подменяет каскад dns-ai → comss → geohide для имён своей
группы; незаданные группы остаются на каскаде. Имя относится к группе по
`_dns_namespace_route` (`*youtube*` → youtube, `*telegram*`/`*.t.me` → telegram,
`*whatsapp*`, `*discord*`, остальной набор NRPT — ai_apps).

Тесты: `tests/test_warp_countries.py`, `tests/test_dns_catalog.py`,
дополнения в `tests/test_warp_custom_settings.py`.

## Автоматизация и журнал изменений (1.44.2.45)

- **Страны определяются сами**: `nova_warp_generator.discover_countries` сканирует
  точки Cloudflare, поднимает каждый туннель и замеряет выход (`ip-api`), затем
  пишет каталог. При пустом каталоге в «Настройки…» запускается один раз за
  сеанс (кнопка «Найти страны…» — вручную в любой момент). Вводить хосты не нужно;
  «Править…» остался только для своих серверов.
- **DNS проверяется сам**: при входе на вкладку DNS выполняется «Проверить все»
  (один раз на состав каталога); назначения перечитываются с диска.
- Окно «Профили» при первом открытии сразу шире 900px.
- Адреса DNS резолверов резолвятся живым DNS-запросом, статический список —
   fallback (у заблокированных имён система молчит или отравлена).
- SOCKS5-рукопожатие вынесено в `_socks5_handshake` (было два копия в
  `_socks5_fetch_204` и `_socks5_exit_info`).
- **Удалённые заглушки:** действия `dns_test` из `ACTION_LABELS`/`_ACTION_METHODS`
  (осталось только `dns_test_all`); мёртвая ссылка `_on_dns_test_selected`.
- **Восстановленные звенья:** диспетчер действий больше не падает целиком при
  отсутствующем обработчике (таблица `_ACTION_METHODS`/`_ACTION_JOBS`), выбор
  `dns-ai.ru` для маршрута ведёт на локальный DoH `127.0.0.1`, выбор страны без
  хоста запрещён при сохранении.

## Консистентность окон (1.44.2.46)

- Единая минимальная ширина модальных окон «Профилей» — `PROFILE_DIALOG_WIDTH = 640`
  (настройки генератора, редактор стран); кнопки «Править…»/«Найти страны…»
  перенесены на отдельную строку, чтобы не уходили за край.
- Вкладка DNS: содержимое (резолверы + свой DNS + 9 маршрутов) скроллится в
  canvas фиксированной высоты, поэтому кнопки «Проверить все / Применить /
  Сбросить» всегда на экране; окно профилей стабильно ~900×650.
- Стиль: dev-tools/utility, тёмная тема KALIOPA сохранена (ui-ux-pro-max,
  identity preservation).

## Конструктор AWG 1.5/2.0/3.0/3.1 (1.44.2.48)

Перенесён открытый генератор https://awgconfig.com (HereIamGosu/amnezia-config-gen,
AGPL-3.0): `resources/nova_awg3.py` — профили legacy/awg2/awg3/awg31, WARP-safe
ограничения (`S1..S4=0`, `H1..H4=1..4`, запрет RandomTrailers/HeaderProtection),
случайные тайминги AWG 3.x, ContentPaddingAddition, CSP-протоколы
static/sip/stun/dns/dtls/quic, цепочки I2..I5 (`<r>/<t>/<b>`) и пул
проверенных бинарных payload Cloudflare WARP.

Окно «Профили → Custom AWG → Конструктор…»: профиль, точка входа
(авто-скан/hostname/вручную), порт, количество, IPv6, DNS, CSP-протокол,
цепочки I2..I5, DisableCookies (только 3.1). Генерацию выполняет
`ctx.generate_awg3`; файлы `AWG3_*.conf` падают в `profiles/Custom`, первый
выбирается и подключается.

Сети эндпоинта WARP (`nova_awg3.WARP_ENDPOINT_PREFIXES_V4/V6`) — из того же
источника: их нельзя отдавать в AllowedIPs сплит-пресетов.

## Ручной конструктор Proton (1.44.2.51)

Окно «Профили → AWG Proton → **Конструктор…**» повторяет proton-generation:
выбор сервера (встроенный список), режим **AWG 1.0 / 2.0 / 3.0 / 3.1 / WireSock**,
порт, MTU, keepalive, пресет джанка (обычный/мелкий/свой), свои I1..I5,
поля AWG 3.x (ContentPaddingAddition, Rekey/Reject/Keepalive/Handshake) и флаги
3.1 (RandomTrailers, DisableCookies). Ключ — от текущего аккаунта Proton
(`proton_account.json`), файл пишется в `profiles/AWG Proton`.

В конструктор AWG добавлены поля «Свои I1..I5»: заполненные значения имеют
приоритет над генерацией.

## Конструкторы Xray и MASQUE (1.44.2.52)

- **Xray** → «Профили → Xray → **Конструктор…**»: протокол VLESS / VMess /
  Trojan / Shadowsocks, адрес, порт, UUID/пароль, flow, сеть (TCP/WS/gRPC/H2/
  httpupgrade/XHTTP), security (none/TLS/REALITY), SNI, fingerprint, ALPN,
  path, host, pbk/sid/spx, SS-метод, имя; кнопка «Случайный UUID». На выходе —
  ссылка `vless://…`/`vmess://…`/`trojan://…`/`ss://…`, профиль импортируется
  в группу «Xray».
- **MASQUE** → «Профили → MASQUE → **Конструктор…**»: имя профиля и устройства,
  регистрация через `nova-go masque register` в группу «MASQUE».

## Массовая генерация WARP: AWG 3.x (1.44.2.53)

«Профили → AWG Cloudflare → **Настройки…**» выбирает профиль конфигурации:
`AWG 1.5 (junk)`, `AWG 2.0`, **`AWG 3.0`** (по умолчанию), `AWG 3.1`. Хранится в
`temp/warp-batch-settings.json`.

- AWG 3.0/3.1 добавляет случайные тайминги (Rekey/Reject/Keepalive/Handshake),
  `ContentPaddingAddition` и цепочки I2..I5; профили проходят проверку
  `wireproxy-awg` (`_probe_config`). Для 3.1 включается `DisableCookies`.
- Неподдерживаемый ключ — откат на проверенный legacy-формат.
