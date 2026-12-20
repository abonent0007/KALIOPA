# AGENTS.md — KALIOPA (приватный форк Nova, инструкции для AI-агента)

> Правила для агентов, работающих в этом репозитории. Человеческая документация — `README.md`.
> Глубокие детали — `docs/agents/*.md` (карта — `docs/agents/README.md`); открывай их только если задача этого касается.
> Читай этот файл первым. `nova.pyw` — ~34.8K строк: никогда не читай его целиком.
> Актуализировано: **2026-12-20** (версии, тесты, ветка и состояние рабочего дерева проверены).

## Проверка обновлений модулей (каждая сессия)

При старте **каждой новой сессии OpenCode** и **после сжатия (compaction)**:

1. Прочитать `docs/agents/module-updates.md`.
2. Выполнить `python tools/check_module_updates.py --quiet`.
3. Если есть обновления — сообщить списком и предложить план. Не обновлять
   автоматически: backup → обновление одного модуля → тесты → живая проверка → сборка.
4. Если проверка недоступна (нет сети / GitHub rate limit) — сказать явно.

Кэш проверки — 12 часов; `--force` игнорирует кэш. Источники и процедура обновления
каждого модуля — в `docs/agents/module-updates.md`.

## Что это за проект

KALIOPA — приватный форк Nova для личного использования: Windows-приложение для
восстановления доступа к заблокированным сайтам — обход DPI (zapret/winws, WinDivert),
раздельная маршрутизация (WARP/MASQUE, Opera VPN, Tor, профили), подбор стратегий
обучения (Rust-движок), Telegram-релей с нейтральным SNI.

- Версия приложения: **1.44.2.53** (`resources/nova_metadata.py`; база upstream — 1.44.2).
- Rust workspace: **1.43.2** (`nova-rs/Cargo.toml`; edition 2024, rust-version 1.90).
- Стек: Python 3.14 + tkinter (GUI), Rust 1.90+ (движок/обучение/пробы/TLS),
  Go 1.26.3 (`nova-go` — MASQUE/WARP, SOCKS5) и Go 1.27 (`nova-xray` —
  VLESS/VMess/Trojan/SS), WinDivert/WFP.
- Upstream: https://github.com/confeden/Nova; приватный форк (origin):
  https://github.com/abonent0007/KALIOPA; рабочая ветка — `personal`.

## Зависимости и окружение

- **Python 3.14** (`py` или `%LOCALAPPDATA%\Programs\Python\Python314\python.exe`).
  На этой машине `python` в PATH — 3.13, а `py` — 3.14; для сборки и тестов бери 3.14.
- Python runtime-пакеты (по `module-sources` в `docs/agents/module-updates.md`):
  requests 2.34.2, urllib3 2.8.0, certifi 2026.10.23, httpx 0.28.1, Pillow 13.0.0,
  pystray 0.19.5, cryptography 50.0.2. Для сборки: PyInstaller 6.19+, pywebview,
  pythonnet, pillow, pystray. `requirements.txt`/`pyproject.toml` в репозитории нет.
- **Rust 1.90+** (workspace `nova-rs/`, зависимости зафиксированы в `nova-rs/Cargo.lock`).
- **Go**: `nova-go/go.mod` — `go 1.26.3`, `nova-xray/go.mod` — `go 1.27`;
  оба содержат `replace` на соседний каталог `../../Nova Android/...` (зависимости — `go.sum`).
- **Inno Setup 6** (ISCC) — для установщика; staging-сборка может идти без него.
- Не входят в upstream и лежат локально: `bin/`, часть `profiles/`, `icon.ico`,
  ключи `tgrelay/cf_ws.key` и `awg/opera_relay.key`.

## Репозиторий ≠ установленное приложение (читать первым!)

- Этот каталог — **исходники**. Установленная программа
  `%LOCALAPPDATA%\Nova\Nova.exe` — **замороженная PyInstaller-сборка**.
- Правки в исходниках **не влияют** на установленную копию. Рестарт exe их не подхватывает —
  нужна пересборка (`Inno.py`) или overlay-скрипт (`tools\install_overlay.ps1`).
- Артефакты сборки: `%USERPROFILE%\Documents\build` (вне репозитория). Staging-папка:
  `%USERPROFILE%\Documents\build\Inno\v<version>\Nova` (сейчас `v1.44.2.53\Nova\Nova.exe`);
  промежуточные файлы PyInstaller — `%USERPROFILE%\Documents\build\temp_inno\{dist,work}`.
- Не редактируй установленную папку напрямую (допустима только осознанная замена exe с бэкапом).

## Сборка (кратко; детали — docs/agents/build.md)

- Полный установщик: `py Inno.py` — требует Python 3.14 + PyInstaller, Go 1.26+/1.27,
  Inno Setup 6, сестринский репозиторий `Nova Android` (для `replace` в go.mod), `bin/`, `profiles/`.
- В этом форке перед полной сборкой **обязателен `NOVA_SKIP_LIST_SYNC=1`**: иначе `Inno.py`
  вызывает `list_publish.publish_lists`, который коммитит и пушит списки в `confeden/nova_updates`.
- Android-форк: `%USERPROFILE%\Documents\Nova-Android-Fork`; для `replace` нужен каталог
  `%USERPROFILE%\Documents\Nova Android` (junction на форк). На 2026-12-20 junction отсутствует —
  без него Go-часть не собрать. Зависимости Go — `tools/deps/fetch_go_deps.sh` в Android-форке.
- Только staging (без установщика и Go): те же шаги, но с env-флагами
  `NOVA_SKIP_NOVA_GO=1 NOVA_SKIP_NOVA_XRAY=1 NOVA_SKIP_NOVA_ENGINE=1 NOVA_SKIP_TLS_TERMINATOR=1 NOVA_SKIP_LIST_SYNC=1`,
  запуск через Python 3.14:
  `& "$env:LOCALAPPDATA\Programs\Python\Python314\python.exe" Inno.py`.
  `NOVA_KEEP_STAGING=1` — не удалять staging после сборки установщика.
- Версия форка — 4-компонентная в `resources/nova_metadata.py` (`1.44.2.N`); перед сборкой:
  `py tools\bump_fork_version.py` (увеличивает последний компонент).
- PyInstaller 6.19 + Python 3.14: `distutils` НЕ должен быть в `PYI_EXCLUDED_MODULES`
  (локальный фикс; иначе `ValueError: Target module "distutils" already imported as ExcludedModule`).
- `bin/` и `icon.ico` в upstream отсутствуют: `bin/` копируется из установки
  (`%LOCALAPPDATA%\Nova\resources\bin`), `icon.ico` извлекается из `Nova.exe`.
- Примечание: в `docs/agents/build.md` остались старые пути `C:\Users\User\...` и пример версии
  `1.43.2.N` — сверяйся с этим файлом и `%USERPROFILE%`.

## Запуск и отладка

- Одновременно — **только один экземпляр** (порты 1369–1380, WinDivert/WFP). Выход — через трей,
  не убивать процесс принудительно (оставит системный прокси/маршруты).
- PAC: `http://127.0.0.1:1369/nova.pac` (перегенерируется при изменениях; прописывается в реестр).
- Порты: **1369** PAC · **1370** основной SOCKS5 (WARP/MASQUE/VLESS) · **1371** вторичный HTTP
  (Opera; Tor — 1375/1378, импортированный профиль — 1379/1380) · **1372** Telegram-релей ·
  **1374** слушатель TLS-терминатора.
- Temp/логи: `<app>\temp\` (`nova.pac`, `tls_terminator.log`, `*.pid`); у установленной копии —
  `%LOCALAPPDATA%\Nova\temp\`.
- Быстрые проверки:
  `curl.exe -s -o NUL -w "%{http_code}" --socks5-hostname 127.0.0.1:1370 https://www.gstatic.com/generate_204` (204),
  `curl.exe ... --proxy http://127.0.0.1:1371 ...` (204), затем проверить правила в PAC.

## Карта кода (детали — docs/agents/architecture.md)

| Область | Где |
|---|---|
| GUI, PAC, маршрутизация, оркестрация | `nova.pyw` (~34.8K строк; якоря на 1.44.2.53: `generate_pac` ~8654, `FindProxyForURL` ~9221, `FindProxyForURLEx` ~9461; при обновлениях искать grep-ом) |
| Решения транспорта по приложениям | `resources/nova_routing_backends.py` |
| Цепочки попыток TCP (warp/opera/direct) | `resources/nova_transport_plans.py` |
| Синхронизация списков | `resources/nova_list_sync.py` |
| Профили: Proton, VLESS/Xray, подписки, конструкторы | `resources/nova_proton.py`, `nova_vless.py`, `nova_vless_constructor.py`, `nova_subscriptions.py`, `nova_issuance.py`, `nova_awg3.py` |
| Прочее в `resources/` | DNS/DoH, WARP-генератор и страны, Tor, Opera feed/failover, ротация профилей, публичные релеи, relay identity, UI-layout, process hygiene |
| Rust-движок/обучение/пробы/TLS | `nova-rs/crates/*` (core, learn, probe, zapret, tls, tgrelay, tgrelay-net, health, cloudflare, cli) |
| Telegram-релей | `tgrelay/` (WS/CF relay, фазы, транспорт, terminator, persona) |
| Перехват/редиректы | `NovaDivert/` (WinDivert observer/redirect), `NovaWFP/` (WFP TCP/UDP proxy) |
| Go-помощники | `nova-go/` (MASQUE/WARP/SOCKS5), `nova-xray/` (VLESS/VMess/Trojan/SS) |
| Стратегии winws | `strat/*.json`; маски ClientHello/QUIC — `fake/*.bin`; версии движка и zapret2 — `docs/agents/engine-upgrades.md` |
| Документы по узлам/DNS | `docs/agents/` (`routing.md`, `dns-unblock.md`, `proton-and-vless.md`, `zapret2.md`, `warp-countries-and-dns.md`, `chatgpt-opera.md`, `state-2026-11-01.md`, `roadmap-1.44.3.md`) |
| Домены/IP | `list/*.txt`, `ip/*.txt` |
| Профили окружения | `profiles/` (AWG Proton, AWG Cloudflare, Custom, MASQUE, VLESS) |
| Скрипты и тесты | `tools/` (сборка/проверки, `route-editor`), `tests/` (`unittest`), `docs/releases/` |
| Решения | `docs/adr/0001..0004` |

## Модель маршрутизации (кратко; детали — docs/agents/routing.md)

Порядок правил PAC (1.44.2.53 / upstream 1.44.2 + локальные патчи):
`user_direct → user_ru → user_eu → eu_over_exclude → exclude → локальные TLD
(.ru/.su/.рф/…) → DIRECT (наш патч) → явные режимы приложений → AI-домены → eu → youtube →
ru → discord → telegram → whatsapp → Cloudflare-IP fallback →
foreign-default (наш патч, по умолчанию VPN)`.

- `list/main.txt` — RU-список (блокировки DPI → туннель), `list/second.txt` — EU (гео → зарубежный
  выход), `list/exclude.txt` — всегда DIRECT; также `ai/cloudflare/youtube/telegram/whatsapp/discord/games/rkn`.
- Ключевые env: `NOVA_PAC_KILLSWITCH=1` (закрывать при падении VPN), `NOVA_PAC_FOREIGN_VPN_DEFAULT=1`
  (по умолчанию: весь не-локальный трафик через VPN; `=0` — DIRECT),
  `NOVA_LOCAL_DIRECT_TLDS=.by,.kz` (доп. локальные зоны к `.ru/.su/.рф/...`),
  `NOVA_DNS_CACHE_TTL=300` / `NOVA_DNS_NEGATIVE_TTL=60` (TTL DNS-кэша, секунды),
  `NOVA_PROFILE_ROTATION=0` (отключить авторотацию узлов профиля),
  `NOVA_ROUTING_BACKEND=auto|current|public-hybrid|windivert-hybrid`.

## Конвенции кода

- Python: UTF-8, ставка на стандартную библиотеку; модули — `resources/nova_*.py`. Правки в
  `nova.pyw` — точечные (файл ~34.8K строк), не перечитывать и не переформатировать целиком.
- Тесты: `unittest`, файлы `tests/test_*.py`; в тестах `resources/` добавляется в `sys.path`
  (см. существующие тесты). Новую логику по возможности покрывать тестом.
- Внешние вызовы (`requests`, `urllib.request`, `socket`, `subprocess`, `ctypes.windll`) — в `try/except`;
  новые URL/IP/порты/пути не хардкодить: env или именованные константы (`docs/agents/static-analysis.md`).
- Rust: workspace edition 2024; **не менять `panic = "unwind"`** в release-профиле.
- Go: `nova-go` и `nova-xray` — раздельные модули, зависимости не смешивать.
- Документы и комментарии — на русском; коммиты — conventional commits на английском
  (`feat(scope): ...`, `docs(agents): ...`, `docs(release): ...`), в релизных коммитах версия.
- Идентичность: отображаемое имя — **KALIOPA** (окно, сплэш, трей, диалоги, installer), но имена
  exe/папки/мьютекса/процессов и путь AppData остаются **Nova**.
- Не коммитить секреты, ключи, `bin/`, `temp/`, локальные профили, `.opencode/`, сборки (`.gitignore`).

## Локальные модификации (не из upstream) — при обновлении исходников переприменить

1. **PAC локальные TLD → DIRECT** (`.ru`, `.su`, `.рф`/punycode, `.москва`, `.moscow`, `.рус`,
   `.дети`, `.tatar`) + опция `foreign_default` (`nova.pyw`, `generate_pac`,
   `resources/nova_local_direct.py`).
2. **`Inno.py`: `distutils` удалён из `PYI_EXCLUDED_MODULES`** (баг PyInstaller 6.19 на Python 3.14).
3. **`Inno.py`: повторная сборка в существующий staging** (`dirs_exist_ok=True`) и нейтральный
   `routing_settings.json` при отсутствии источника — иначе clean build падает на копировании/ISS.
4. Рабочие артефакты сборки: `bin/` (из установки), доп. `profiles/`, `icon.ico`. Не коммитить.
5. **`foreign_default` по умолчанию VPN**: весь не-.ru трафик без совпадений → VPN/прокси;
   `NOVA_PAC_FOREIGN_VPN_DEFAULT=0` / `"foreign_default":"direct"` — откат.
6. **Seed-стратегии обфускации** в `strat/general.json`: Google TLS/QUIC, `sniext`, VK kyber.
7. **Security backport** (`nova.pyw`): self-deletion и admin relaunch без `shell=True`
   (`--cleanup-old-exe`, `subprocess.list2cmdline`).
8. **Relay identity dynamic** (`nova.pyw` + `resources/nova_relay_identity.py`): логин
   `nova-pc-<version>` собирается из версии, под которую выпущен `profiles/opera_relay.key`,
   а не из `CURRENT_VERSION` и не из константы. Модуль берёт версии из релизов upstream,
   проверяет ключ пробой через WARP и кэширует рабочую версию в `temp/relay_identity.json`
   и `profiles/opera_relay.version`. При ротации ключа обновить файл ключа; версия
   определится сама, при необходимости — `NOVA_RELAY_KEY_VERSION`.
9. **Брендинг KALIOPA**: отображаемое имя — `KALIOPA` (заголовок окна, сплэш, трей, меню
   «Перезапустить KALIOPA», диалоги, `MyAppName` в `NovaInstaller.iss`); фон — `img/background.png`
   (генерируется `tools/make_background.py`, встраивается в exe при сборке).

Остальные отличия форка (конструкторы AWG/Xray/MASQUE, WARP-генерация, DNS-вкладка, Route Lab
и т.д.) — в таблице `README.md`, `docs/releases/v*.md` и `docs/agents/changelog-*.md`.

## Обновления

- Списки: `nova_list_sync.sync_from_network` — `manifest.json` + sha256 из `confeden/nova_updates/nova_pc`
  через зеркала (raw.githack, raw.githubusercontent, jsdelivr) и прокси; выполняется при старте
  установленной сборки. В личном форке обновлять через `nova_list_sync`; **не запускать
  `list_publish.py`** — он коммитит и пушит списки в `confeden/nova_updates`.
- Профили: Proton issuance (`nova_proton/nova_issuance`), подписки (`nova_subscriptions`).
  Ключи `tgrelay/cf_ws.key` и `awg/opera_relay.key` намеренно отсутствуют upstream (инфраструктура автора).
- Перед релизной сборкой: `py tools\bump_fork_version.py` → сборка с `NOVA_SKIP_LIST_SYNC=1` →
  проверки → запись `docs/releases/v<version>.md` с SHA-256 установщика.

## Обфускация и SNI

- winws-стратегии: multisplit/fakeddisorder/hostfakesplit, `fake-tls-mod rnd/rndsni/dupsid/padencap`,
  `split-pos=sniext`, fake QUIC; маски — `fake/*.bin` (есть kyber-hello для vk/rutracker).
- TLS-терминатор (`nova-tls`) с JA4-профилями chrome/firefox/yandex для TG-релея; нейтральный SNI
  (`www.` своей зоны) — ADR 0004; классификация отказа туннеля по фазам — ADR 0003.
- Известный пробел: kyber-маски не используются в сидах `strat/*.json`; `sniext` — только в cloudflare/discord.

## Тесты и проверки

- `py -m py_compile nova.pyw`
- `py -m unittest discover -s tests -p "test_*.py"` — **485 тестов в 62 файлах** (прогон 2026-12-20: OK, ~11 с).
- `py tools\static_analysis.py` — замена линтера: неиспользуемые импорты, инвентарь
  статических значений, внешние вызовы без `try` (на 2026-12-20: `unused_imports=0`, `unguarded_calls=0`,
  `static_values=743`, `unguarded_setup=16` — справочно; код возврата 0 — чисто, 1 — находки).
  Детали — `docs/agents/static-analysis.md`.
- `py tools\import_scan.py` — проверка локальных импортов `nova_*`/`tgrelay` в сборке
  (на 2026-12-20: `files=164 missing=0`).
- `py tools\route_policy_check.py` — проверка PAC/маршрутов против установленного
  `routing_settings.json`; при локальных настройках, отличных от политики, возвращает 1
  (это не ошибка кода).
- Rust (из `nova-rs/`): `cargo test --workspace`; TLS-формы: `cargo test -p nova-tls --features shape`;
  таблица фаз: `NOVA_UPDATE_PHASE_TABLE=1 cargo test -p nova-probe --test table`.
  CI выполняет оба основных прогона: `.github/workflows/build_tls_terminator.yml`.
- Release-профиль (`nova-rs/Cargo.toml`): не менять `panic = "unwind"` — паника пробы не должна
  ронять процесс, который останавливает winws и восстанавливает системный прокси.
- После изменений: PAC жив, 1370/1371 отвечают 204, для `.ru` прямой путь быстрее туннелей
  (замер 2026-10-18: 167–432 мс direct против 460–810 мс через туннели).
- Перед правками — бэкап: `C:\lib\backup-nova\` (pre/post zip).

## Личный локальный форк и Git

- Это локальный форк **только для личного использования**. Не публиковать его и не пушить
  в публичные репозитории.
- `origin` = https://github.com/abonent0007/KALIOPA.git (push), `upstream` =
  https://github.com/confeden/Nova (только fetch; `pushurl = no_push`).
- Текущая ветка — `personal` (отслеживает `origin/main`); HEAD на 2026-12-20:
  `db408a4 docs(release): KALIOPA 1.44.2.53 SHA-256`.
- Обновление upstream: `git fetch upstream`, затем `git log --oneline personal..upstream/main`
  и merge/rebase в `personal`.
- Источники списков и профилей остаются стоковыми: не менять `nova_list_sync`, `nova_proton`,
  `nova_subscriptions`, `nova_issuance` и адреса ресурсов обновления.
- Версия форка — `CURRENT_VERSION = "1.44.2.N"` в `resources/nova_metadata.py` (сейчас `1.44.2.53`);
  перед новой сборкой: `py tools\bump_fork_version.py`.
- Автообновление самой программы отключено (`UPDATE_URL = ""`, кнопка скрыта, updater
  выходит сразу). Из сети остаются только списки и профили; не включать upstream updater.
- При сбое обновления профилей или смене сервера смотреть изменения upstream только в
  profile-update коде: `powershell -ExecutionPolicy Bypass -File tools/check_upstream_profile_updates.ps1 -Diff`;
  переносить вручную, не меняя стоковые адреса.
- Локальные профили (кроме стокового `profiles/AWG Proton/proton_nodes.json`), `bin/`, `temp/`,
  `.opencode/`, сборки и секреты не коммитятся (`.gitignore`).
- Сборка — в `%USERPROFILE%\Documents\build`.
- **Незакоммиченные изменения на 2026-12-20** (проверено по `.git/index` и рабочему дереву):
  modified — `resources/nova_metadata.py` (в индексе 1.44.2.47, в файле 1.44.2.53),
  `img/background.png`; untracked — `img/background2.png`,
  `tools/route-editor/routes/kaliopa-clean.json`. Это правки владельца: не откатывать и не
  удалять их без подтверждения; перед коммитом проверять `git status`.

## Границы

- Не запускать два экземпляра; не убивать Nova принудительно; выход — через трей.
- Не коммитить секреты/ключи; не публиковать `bin/`; соблюдать `THIRD_PARTY_NOTICES.md`.
- Не откатывать и не перезаписывать незакоммиченные правки владельца без подтверждения.
- Не менять дефолты маршрутизации «по вкусу»: сначала замеры (blockcheck/live-probes), потом правки.
- Трудные задачи: сначала второе мнение (Council/Google AI), затем локальная верификация.

<!-- Added: 2026-11-01 -->
## ChatGPT / Opera routing (2026-11-01)

ChatGPT web is unreachable via Cloudflare WARP, Tor and direct RU (403), but loads in a real headed browser through the Opera VPN secondary slot (EU, exit SE). Nova must keep `secondary.mode=opera`, `opera_region=EU`, and `routes.ai_apps=opera`; Opera bootstrap must skip dead relays, try direct discover before the published feed, and always use `-server-selection fastest`. MTProto must never use `opera-http` or Tor HTTP egress. Full measurements: docs/agents/chatgpt-opera.md; build state: docs/agents/state-2026-11-01.md.
