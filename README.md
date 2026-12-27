<p align="center">
  <img src="docs/banner.svg" alt="MyVTuber Studio — PNGTuber, Virtual Camera" width="100%">
</p>

<p align="center">
  <a href="#russian"><img src="https://img.shields.io/badge/Читать_на_русском-8B5CF6?style=for-the-badge" alt="Читать на русском"></a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Windows-11-0078D4?logo=windows&logoColor=white" alt="Windows 11">
  <img src="https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/License-Noncommercial-8B5CF6" alt="Noncommercial license">
</p>

<a name="english"></a>

## English

**MyVTuber Studio** is a Windows studio for PNG characters. Speak into your microphone to animate the character in the live preview. The virtual camera sends frames to OBS, Discord, and Zoom.

**Community** · [Discord](https://discord.gg/qS9nBYCm4w) · [All lastdream76 links](https://lastdream76.github.io/lastdream76-links/)

[Character](#character) · [Installation](#installation-on-windows) · [Custom models](docs/MODEL_GUIDE.md) · [Run from source](#run-from-source) · [Build](#build)

### Character

The studio includes the generated chibi and the original drawn model. Choose **Chibi** or **Drawn** in the model selector, or use **Add model…** to save multiple custom image pairs and switch between them. Both built-in models have transparent backgrounds. Custom art or photos also render with transparency when their PNGs contain an alpha channel; prepare transparent RGBA PNGs for a see-through background.

| Idle | Talking |
| :---: | :---: |
| <img src="assets/models/model3/idle.png" width="180" alt="Chibi idle"> | <img src="assets/models/model3/talking.png" width="180" alt="Chibi talking"> |

| Drawn idle | Drawn talking |
| :---: | :---: |
| <img src="assets/models/model2/idle.png" width="180" alt="Drawn idle"> | <img src="assets/models/model2/talking.png" width="180" alt="Drawn talking"> |

### Features

The mouth responds to voice volume. Smooth swaying and bouncing add movement. Use the built-in chibi or your own PNGs.

The studio supports live preview, character positioning and scaling, camera resolution and FPS settings.

MyVTuber checks the latest published GitHub release at startup. You can disable this in **General** or check manually. When a newer version is found, the app offers to open its release page.

See the [model guide](docs/MODEL_GUIDE.md) for instructions on preparing your own PNGs. The guide is in Russian.

The static project website is published at [lastdream76.github.io/MyVTuber-Studio](https://lastdream76.github.io/MyVTuber-Studio/).

### Installation on Windows

1. Download `MyVTuber_Setup.exe` from [Releases](https://github.com/lastdream76/MyVTuber-Studio/releases) when a release is available. Otherwise, build the installer using the instructions below.
2. Run setup on Windows 10/11 x64. Review the project license, choose an empty folder, and select whether to install the Unity Capture virtual-camera component and shortcuts. Setup requests administrator rights for the per-machine installation and Windows camera registration.
3. Open MyVTuber Studio from a selected shortcut. In **Microphone**, select your input device and adjust the voice threshold.
4. If installed, click **Start virtual camera** and select **MyVTuber Camera** in OBS, Discord, or Zoom. Without the optional component, virtual-camera output is unavailable.

The camera uses the bundled Unity Capture DirectShow filter; OBS is optional. The installer displays the project's [LICENSE](LICENSE), not a separate creator-written EULA. To uninstall, close MyVTuber Studio and camera applications, then use **Installed apps** in Windows or run `MyVTuber_Uninstall.exe`. The uninstaller removes only camera registrations that it can verify belong to this installation and asks whether to keep the settings in `%LOCALAPPDATA%\MyVTuber`.

### Transparent background in OBS

In MyVTuber Studio's **Camera** tab, leave **Transparent OBS output (ARGB)** enabled. The bundled Unity Capture filter now advertises ARGB before RGB24, allowing OBS to preserve alpha with automatic format selection. If the background is still opaque, set **Video Format** to **ARGB** in the **MyVTuber Camera** Video Capture Device properties; RGB24 discards transparency. The **Copy transparent OBS URL** Browser source remains available as an alternative.

### Run from source

Requirements are Windows 10/11 x64 and Python 3.11+. You can open the project in PyCharm.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

If activation is unavailable, use `.\.venv\Scripts\python.exe` with the desired arguments from the project directory. Source-run settings are saved in the project-root `settings.json`; the bundled application uses `%LOCALAPPDATA%\MyVTuber\settings.json`.

### Build

With the environment activated, run

```powershell
.\build_release.ps1
```

The script builds `dist/MyVTuber.exe` and `dist/MyVTuber_Setup.exe` using PyInstaller and the .NET Framework compiler. It runs the packaged app's asset/render self-test after building the EXE. Build outputs are not code-signed unless you sign them separately with a trusted code-signing certificate.

To run tests

```powershell
python -m unittest discover -s tests -v
```

GitHub Actions also runs Windows tests. Testing the actual camera and microphone requires the corresponding devices. The self-test does not install or verify a Windows camera registration.

### Publishing a release

Set the version in `core/version.py`, commit and push the changes, then push a matching tag such as `v1.0.1`. The Windows release workflow attaches the installer and standalone EXE to a GitHub Release.

```powershell
git tag -a v1.0.1 -m "MyVTuber Studio 1.0.1"
git push origin v1.0.1
```

### License

The [MIT-based terms](LICENSE) permit noncommercial use. Commercial rights are reserved (ARR). Monetized streams, paid productions, and other commercial use require written permission.

Unity Capture retains its MIT license. See [THIRD_PARTY_NOTICES.txt](camera_setup/THIRD_PARTY_NOTICES.txt).

---

<a name="russian"></a>

## Русский

<a href="#english"><img src="https://img.shields.io/badge/Read_in_English-8B5CF6?style=for-the-badge" alt="Read in English"></a>

**MyVTuber Studio** — студия для PNG-персонажей на Windows. Поговори в микрофон или нажми клавишу, и персонаж оживёт в предпросмотре. Виртуальная камера передаёт кадр в OBS, Discord и Zoom.

**Сообщество** · [Discord](https://discord.gg/qS9nBYCm4w) · [Все ссылки lastdream76](https://lastdream76.github.io/lastdream76-links/)

[Персонаж](#персонаж) · [Установка](#установка-на-windows) · [Свои модели](docs/MODEL_GUIDE.md) · [Запуск из исходников](#запуск-из-исходников) · [Сборка](#сборка)

### Персонаж

В студии есть сгенерированный чибик и рисованная модель. Выбери **Chibi** или **Drawn** в списке моделей. Слева рот закрыт, справа открыт.

| Idle | Talking |
| :---: | :---: |
| <img src="assets/models/model3/idle.png" width="180" alt="Чибик с закрытым ртом"> | <img src="assets/models/model3/talking.png" width="180" alt="Чибик с открытым ртом"> |

| Рисованная, рот закрыт | Рисованная, рот открыт |
| :---: | :---: |
| <img src="assets/models/model2/idle.png" width="180" alt="Рисованная с закрытым ртом"> | <img src="assets/models/model2/talking.png" width="180" alt="Рисованная с открытым ртом"> |

### Возможности

Рот реагирует на громкость голоса. Плавное покачивание и подпрыгивание добавляют движение. Можно использовать встроенного чибика или свои PNG.

Доступны предпросмотр, перемещение и масштабирование персонажа, настройка FPS и разрешения камеры.

При запуске программа проверяет последний опубликованный релиз GitHub. Проверку можно отключить в **General** или запустить вручную. При обнаружении новой версии приложение предложит открыть страницу релиза.

Как подготовить свои PNG, описано в [руководстве по моделям](docs/MODEL_GUIDE.md).

Статический сайт проекта публикуется на [lastdream76.github.io/MyVTuber-Studio](https://lastdream76.github.io/MyVTuber-Studio/).

### Установка на Windows

1. Скачай `MyVTuber_Setup.exe` из [Releases](https://github.com/lastdream76/MyVTuber-Studio/releases), когда будет опубликован выпуск. Если выпуска ещё нет, собери установщик по инструкции ниже.
2. Запусти установщик на Windows 10/11 x64. Ознакомься с лицензией проекта, выбери пустую папку и укажи, устанавливать ли компонент виртуальной камеры Unity Capture и ярлыки. Для установки в Program Files и регистрации камеры Windows запросит права администратора.
3. Открой MyVTuber Studio с выбранного ярлыка. В разделе **Microphone** выбери устройство ввода и настрой порог речи.
4. Если компонент камеры установлен, нажми **Start virtual camera** и выбери **MyVTuber Camera** в OBS, Discord или Zoom. Без этого необязательного компонента виртуальный видеовыход недоступен.

Камера использует DirectShow-фильтр Unity Capture; OBS устанавливать не нужно. Установщик показывает `LICENSE` проекта, а не отдельную придуманную лицензию. Для удаления закрой MyVTuber Studio и приложения, использующие камеру, затем открой **Установленные приложения** Windows или запусти `MyVTuber_Uninstall.exe`. Удалитель снимает только регистрацию камеры, принадлежность которой этой установке может подтвердить, и спросит, оставить ли настройки в `%LOCALAPPDATA%\MyVTuber`.

### Прозрачный фон в OBS

Оставь включённой настройку **Transparent OBS output (ARGB)** во вкладке **Camera**. Теперь фильтр Unity Capture сначала предлагает формат ARGB, чтобы OBS мог автоматически сохранить прозрачность. Если фон всё ещё непрозрачный, в свойствах источника **MyVTuber Camera** выбери **Video Format: ARGB**; формат RGB24 отбрасывает альфа-канал. Источник **Browser** с URL из **Copy transparent OBS URL** остаётся альтернативой.

### Запуск из исходников

Нужны Windows 10/11 x64 и Python 3.11+. Проект можно открыть в PyCharm.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

Если активация недоступна, используй `.\.venv\Scripts\python.exe` с нужными аргументами из корня проекта. При запуске из исходников настройки сохраняются в `settings.json` в корне проекта; установленное приложение использует `%LOCALAPPDATA%\MyVTuber\settings.json`.

### Сборка

В активированном окружении выполни

```powershell
.\build_release.ps1
```

В `dist` появятся `MyVTuber.exe` и `MyVTuber_Setup.exe`. Скрипт использует PyInstaller и компилятор .NET Framework; после сборки EXE запускается self-test ресурсов и рендеринга. Сборка не подписывается сертификатом кода автоматически.

Для запуска тестов

```powershell
python -m unittest discover -s tests -v
```

GitHub Actions также запускает тесты на Windows. Проверка реальной камеры и микрофона требует соответствующих устройств. Self-test не устанавливает и не проверяет регистрацию камеры Windows.

### Публикация релиза

Укажи версию в `core/version.py`, отправь изменения и затем создай и отправь соответствующий тег, например `v1.0.1`. Workflow прикрепит установщик и обычный EXE к GitHub Release отдельными файлами.

```powershell
git tag -a v1.0.1 -m "MyVTuber Studio 1.0.1"
git push origin v1.0.1
```

### Лицензия

Для некоммерческого использования действуют [условия на основе MIT](LICENSE). Коммерческие права сохранены за правообладателем (ARR). Для монетизированных трансляций, платных работ и другого коммерческого использования требуется письменное разрешение.

Unity Capture сохраняет свою лицензию MIT, см. [THIRD_PARTY_NOTICES.txt](camera_setup/THIRD_PARTY_NOTICES.txt).
