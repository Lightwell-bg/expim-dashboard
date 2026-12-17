# Выкладка дашборда на сервер (https://expim.centerai.eu)

Что получится: дашборд откроется по адресу https://expim.centerai.eu. Он работает в Docker-контейнере, перед ним стоит ваш nginx с сертификатом. Другие сайты на сервере (например, vira.centerai.eu) эти шаги не трогают: дашборд использует порт 18010 (порт 8010 на сервере уже занят другим приложением). Проверить, что порт свободен: `sudo ss -ltnp | grep ':18010 ' || echo свободен`.

Важно: **доступ открытый, без пароля** (это ваше решение). Любой, у кого есть ссылка, увидит цифры и сможет добавлять поступления и продажи. Не публикуйте ссылку без необходимости.

Все команды для сервера вставляются в окно, где вы подключились к серверу по SSH. Сервер работает на Ubuntu, оболочка там bash. Команды вставляются правой кнопкой мыши или сочетанием Ctrl+V, выполняются клавишей Enter.

## Шаг 1. DNS: адрес expim.centerai.eu

1. Откройте панель управления доменом на adman.com и зайдите в DNS-записи домена centerai.eu (раздел может называться «DNS-записи», «DNS Records» или «Управление зоной»).
2. Нажмите «Добавить запись» («Add record»).
3. Заполните: Тип (Type) — `A`; Имя/Хост (Host) — `expim`; Значение (Value/IP) — `37.27.13.102`. TTL оставьте по умолчанию. Сохраните.
4. Подождите 5-30 минут. Откройте PowerShell на своём компьютере (меню «Пуск», введите PowerShell, Enter) и вставьте:

```powershell
Resolve-DnsName expim.centerai.eu
```

Должна появиться строка с типом `A` и адресом `37.27.13.102`.
Если пишет «DNS name does not exist» — подождите ещё и повторите. Если через час то же самое — проверьте, что в имени записи указано `expim`, а не `expim.centerai.eu`, и что тип именно `A`.

## Шаг 2. Подключение к серверу и получение кода

1. В PowerShell на своём компьютере вставьте:

```powershell
ssh vlad@37.27.13.102
```

Если спросит «Are you sure you want to continue connecting», введите `yes` и Enter. Внизу появится приглашение сервера вида `vlad@...:~$`.

2. Скачайте код на сервер (команда создаст папку /opt/expim):

```bash
sudo git clone https://github.com/Lightwell-bg/expim-dashboard.git /opt/expim
sudo chown -R vlad:vlad /opt/expim
```

После команды должна появиться папка: проверьте `ls /opt/expim` — в списке будут `Dockerfile`, `docker-compose.yml`, `backend`, `frontend`.
Если пишет «Permission denied» или «Authentication failed» — репозиторий закрытый; напишите, как вы хотите дать серверу доступ.

## Шаг 3. Запуск дашборда

1. Вставьте:

```bash
cd /opt/expim && sudo docker compose up -d --build
```

Сборка займёт 2-5 минут. В конце появятся строки `Container expim-dashboard Started` или `Running`.

2. Проверка:

```bash
curl -s http://127.0.0.1:18010/api/health
```

Должен появиться короткий ответ с `ok` (например `{"status":"ok"}`).
Если ответа нет или ошибка — посмотрите журнал: `sudo docker compose logs --tail 50 expim` и пришлите вывод.

## Шаг 4. Настройка nginx

1. Скопируйте готовую настройку:

```bash
sudo cp /opt/expim/deploy/nginx/expim.centerai.eu.conf /etc/nginx/sites-available/expim.centerai.eu.conf
sudo ln -s /etc/nginx/sites-available/expim.centerai.eu.conf /etc/nginx/sites-enabled/expim.centerai.eu.conf
```

2. Проверьте настройку:

```bash
sudo nginx -t
```

Должно быть `syntax is ok` и `test is successful`. Если есть ошибка — не продолжайте, пришлите вывод.

3. Примените:

```bash
sudo systemctl reload nginx
```

Ошибок на экране быть не должно.

## Шаг 5. Сертификат (https)

1. Вставьте:

```bash
sudo certbot --nginx -d expim.centerai.eu
```

2. Если спросит адрес почты или согласие — ответьте как обычно для ваших других сайтов. Если спросит про перенаправление (redirect) с http на https — выберите вариант «Redirect» (обычно цифра `2`) и Enter.
3. В конце будет `Congratulations!`.
Если пишет `Challenge failed` или `DNS problem` — DNS ещё не обновился, вернитесь к шагу 1 и дождитесь результата проверки.

## Шаг 6. Проверка

1. На сервере:

```bash
curl -s -o /dev/null -w "%{http_code}\n" https://expim.centerai.eu/
```

Должно появиться `200`. (Не используйте `curl -I`: он шлёт HEAD-запрос, на который приложение отвечает `405`, хотя сайт работает.)

2. Откройте https://expim.centerai.eu в браузере: появится дашборд с демо-данными и замком в адресной строке.
Если вместо этого открывается другой сайт — проверьте, что файл из шага 4 лежит в `/etc/nginx/sites-enabled/` (`ls /etc/nginx/sites-enabled`).

## Шаг 7. Обновление позже

Когда код изменился и вы его загрузили в репозиторий, на сервере:

```bash
cd /opt/expim && git pull && sudo docker compose up -d --build
curl -s http://127.0.0.1:18010/api/health
```

Данные сохраняются: база лежит в отдельном хранилище Docker (volume `expim_data`) и при пересборке не удаляется.

## Шаг 8. Чистая демо-база без удаления данных

База хранится в хранилище `expim_data` в файле `/data/app.db`. Чтобы начать с новой пустой демо-базы, не удаляя старую, укажите другое имя файла:

1. Создайте файл настройки:

```bash
cd /opt/expim && nano docker-compose.override.yml
```

2. Вставьте в открывшееся окно (замените дату на сегодняшнюю):

```yaml
services:
  expim:
    environment:
      APP_DB_PATH: /data/demo-20261217.db
```

3. Сохраните: Ctrl+O, Enter, затем выйдите: Ctrl+X.
4. Примените:

```bash
sudo docker compose up -d
curl -s http://127.0.0.1:18010/api/health
```

Откроется свежая база с демо-данными. Старый файл `app.db` остаётся в хранилище; чтобы вернуться к нему, удалите `docker-compose.override.yml` и повторите `sudo docker compose up -d`.
Не используйте `docker compose down -v` и `docker volume rm`: они стирают все данные.

## Предупреждение

Доступ открытый: любой, у кого есть ссылка https://expim.centerai.eu, может видеть цифры и добавлять операции. Если позже понадобится пароль — это отдельная небольшая доработка (например, пароль на уровне nginx).
