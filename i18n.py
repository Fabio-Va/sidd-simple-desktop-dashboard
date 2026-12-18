"""
Traduzioni dell'interfaccia. La chiave è il testo italiano; ogni lingua ha la sua versione.
Per aggiungere una lingua: aggiungi il codice a LANGUAGES e una colonna in ogni voce di TEXTS.
Testi senza traduzione restano in italiano.
"""

LANGUAGES = [("it", "Italiano"), ("en", "English"), ("fr", "Français"), ("es", "Español"), ("zh", "中文")]
QT_LOCALES = {"it": "it_IT", "en": "en_US", "fr": "fr_FR", "es": "es_ES", "zh": "zh_CN"}

_lang = "it"


def set_language(code):
    global _lang
    _lang = code if code in dict(LANGUAGES) else "it"


def language():
    return _lang


def _(text, **kw):
    """Traduce `text` nella lingua corrente e riempie i segnaposto {nome}."""
    row = TEXTS.get(text)
    out = row.get(_lang, text) if row else text
    return out.format(**kw) if kw else out


# fmt: off
TEXTS = {
    # --- generali
    "(senza titolo)": {"en": "(untitled)", "fr": "(sans titre)", "es": "(sin título)", "zh": "（无标题）"},
    "tutto il giorno": {"en": "all day", "fr": "toute la journée", "es": "todo el día", "zh": "全天"},
    "Espandi": {"en": "Expand", "fr": "Développer", "es": "Expandir", "zh": "展开"},
    "Riduci": {"en": "Collapse", "fr": "Réduire", "es": "Contraer", "zh": "收起"},
    "Aggiorna": {"en": "Refresh", "fr": "Actualiser", "es": "Actualizar", "zh": "刷新"},
    "Elimina": {"en": "Delete", "fr": "Supprimer", "es": "Eliminar", "zh": "删除"},
    "SiDD è già in esecuzione.": {"en": "SiDD is already running.",
                                  "fr": "SiDD est déjà en cours d’exécution.",
                                  "es": "SiDD ya está en ejecución.", "zh": "SiDD 已在运行。"},
    "Non riesco a creare il file di blocco in {path}.": {
        "en": "Can't create the lock file in {path}.", "fr": "Impossible de créer le fichier de verrouillage dans {path}.",
        "es": "No se puede crear el archivo de bloqueo en {path}.", "zh": "无法在 {path} 创建锁定文件。"},
    "Non trovo «{path}»": {"en": "Can't find “{path}”", "fr": "Introuvable : « {path} »",
                           "es": "No encuentro «{path}»", "zh": "找不到“{path}”"},
    "Dati non disponibili": {"en": "No data available", "fr": "Données indisponibles",
                             "es": "Datos no disponibles", "zh": "暂无数据"},

    # --- app / lanciatore
    "App": {"en": "Apps", "fr": "Apps", "es": "Apps", "zh": "应用"},
    "Tocca una tua app per modificarla": {"en": "Tap one of your apps to edit it",
                                          "fr": "Touchez une de vos apps pour la modifier",
                                          "es": "Toca una de tus apps para editarla", "zh": "点击你的应用以编辑"},
    "+ Programma": {"en": "+ Program", "fr": "+ Programme", "es": "+ Programa", "zh": "+ 程序"},
    "+ Link": {"en": "+ Link", "fr": "+ Lien", "es": "+ Enlace", "zh": "+ 链接"},
    "Aggiungi un programma o un file": {"en": "Add a program or a file", "fr": "Ajouter un programme ou un fichier",
                                        "es": "Añadir un programa o un archivo", "zh": "添加程序或文件"},
    "Aggiungi un sito o un link": {"en": "Add a website or a link", "fr": "Ajouter un site ou un lien",
                                   "es": "Añadir un sitio o un enlace", "zh": "添加网站或链接"},
    "Nessuna app. Premi la rotella ⚙ in alto per aggiungerne.": {
        "en": "No apps yet. Press the ⚙ gear at the top to add some.",
        "fr": "Aucune app. Appuyez sur la roue ⚙ en haut pour en ajouter.",
        "es": "No hay apps. Pulsa el engranaje ⚙ arriba para añadir.",
        "zh": "还没有应用。点击顶部的 ⚙ 添加。"},
    "{name}: non trovato su questo computer": {"en": "{name}: not found on this computer",
                                               "fr": "{name} : introuvable sur cet ordinateur",
                                               "es": "{name}: no encontrado en este equipo",
                                               "zh": "{name}：此电脑上未找到"},
    "Non trovo {name} su questo computer.": {"en": "Can't find {name} on this computer.",
                                             "fr": "{name} est introuvable sur cet ordinateur.",
                                             "es": "No encuentro {name} en este equipo.",
                                             "zh": "此电脑上找不到 {name}。"},
    "Apri {name}": {"en": "Open {name}", "fr": "Ouvrir {name}", "es": "Abrir {name}", "zh": "打开 {name}"},
    "Scegli cosa aprire": {"en": "Choose what to open", "fr": "Choisissez quoi ouvrir", "es": "Elige qué abrir",
                           "zh": "选择要打开的项目"},
    "non trovato": {"en": "not found", "fr": "introuvable", "es": "no encontrado", "zh": "未找到"},
    "Non riesco ad aprirlo.": {"en": "Can't open it.", "fr": "Impossible de l’ouvrir.", "es": "No puedo abrirlo.",
                               "zh": "无法打开。"},
    "Sposta prima": {"en": "Move earlier", "fr": "Déplacer avant", "es": "Mover antes", "zh": "前移"},
    "Sposta dopo": {"en": "Move later", "fr": "Déplacer après", "es": "Mover después", "zh": "后移"},
    "Rinomina…": {"en": "Rename…", "fr": "Renommer…", "es": "Renombrar…", "zh": "重命名…"},
    "Rinomina": {"en": "Rename", "fr": "Renommer", "es": "Renombrar", "zh": "重命名"},
    "Rimuovi": {"en": "Remove", "fr": "Retirer", "es": "Quitar", "zh": "移除"},
    "Nome:": {"en": "Name:", "fr": "Nom :", "es": "Nombre:", "zh": "名称："},
    "Nome": {"en": "Name", "fr": "Nom", "es": "Nombre", "zh": "名称"},
    "Come lo chiamo?": {"en": "What should I call it?", "fr": "Quel nom lui donner ?", "es": "¿Cómo lo llamo?",
                        "zh": "叫什么名字？"},
    "Scegli un'app": {"en": "Choose an app", "fr": "Choisir une app", "es": "Elige una app", "zh": "选择应用"},
    "Scegli un file": {"en": "Choose a file", "fr": "Choisir un fichier", "es": "Elige un archivo", "zh": "选择文件"},
    "Scegli il programma (anche collegamenti .lnk)": {
        "en": "Choose the program (.lnk shortcuts work too)", "fr": "Choisir le programme (raccourcis .lnk acceptés)",
        "es": "Elige el programa (también accesos .lnk)", "zh": "选择程序（也支持 .lnk 快捷方式）"},
    "Sito o link": {"en": "Website or link", "fr": "Site ou lien", "es": "Sitio o enlace", "zh": "网站或链接"},
    "Indirizzo (es. https://mail.google.com, spotify:, discord://, steam://open/main):": {
        "en": "Address (e.g. https://mail.google.com, spotify:, discord://, steam://open/main):",
        "fr": "Adresse (ex. https://mail.google.com, spotify:, discord://, steam://open/main) :",
        "es": "Dirección (p. ej. https://mail.google.com, spotify:, discord://, steam://open/main):",
        "zh": "地址（例如 https://mail.google.com、spotify:、discord://、steam://open/main）："},

    # --- S&P 500
    "Scarico i dati…": {"en": "Downloading data…", "fr": "Téléchargement…", "es": "Descargando datos…",
                        "zh": "正在下载数据…"},
    "3 giorni": {"en": "3 days", "fr": "3 jours", "es": "3 días", "zh": "3 天"},
    "Questo mese": {"en": "This month", "fr": "Ce mois-ci", "es": "Este mes", "zh": "本月"},
    "1 anno": {"en": "1 year", "fr": "1 an", "es": "1 año", "zh": "1 年"},
    "5 anni": {"en": "5 years", "fr": "5 ans", "es": "5 años", "zh": "5 年"},
    "10 anni": {"en": "10 years", "fr": "10 ans", "es": "10 años", "zh": "10 年"},
    "punti": {"en": "points", "fr": "points", "es": "puntos", "zh": "点"},
    "Mercati": {"en": "Markets", "fr": "Marchés", "es": "Mercados", "zh": "市场"},
    "Oro": {"en": "Gold", "fr": "Or", "es": "Oro", "zh": "黄金"},
    "Dettagli: ⚙ → Altro → Esporta log errori": {
        "en": "Details: ⚙ → Other → Export error log", "fr": "Détails : ⚙ → Autre → Exporter le journal des erreurs",
        "es": "Detalles: ⚙ → Otros → Exportar registro de errores", "zh": "详情：⚙ → 其他 → 导出错误日志"},
    "Esporta log errori": {"en": "Export error log", "fr": "Exporter le journal des erreurs",
                           "es": "Exportar registro de errores", "zh": "导出错误日志"},
    "Salva in un file gli errori registrati": {"en": "Save the recorded errors to a file",
                                               "fr": "Enregistrer les erreurs dans un fichier",
                                               "es": "Guardar los errores en un archivo", "zh": "将记录的错误保存到文件"},
    "Nessun errore registrato.": {"en": "No errors recorded.", "fr": "Aucune erreur enregistrée.",
                                  "es": "No hay errores registrados.", "zh": "没有记录任何错误。"},
    "File di testo": {"en": "Text files", "fr": "Fichiers texte", "es": "Archivos de texto", "zh": "文本文件"},
    "Non riesco a salvare il file.": {"en": "I can't save the file.", "fr": "Impossible d’enregistrer le fichier.",
                                      "es": "No puedo guardar el archivo.", "zh": "无法保存文件。"},
    "Meteo non disponibile al momento.": {"en": "Weather not available right now.",
                                          "fr": "Météo indisponible pour le moment.",
                                          "es": "El tiempo no está disponible ahora.", "zh": "暂时无法获取天气。"},
    "Non riesco a leggere il calendario. Controlla la connessione e l’indirizzo iCal.": {
        "en": "I can't read the calendar. Check the connection and the iCal address.",
        "fr": "Impossible de lire l’agenda. Vérifiez la connexion et l’adresse iCal.",
        "es": "No puedo leer el calendario. Revisa la conexión y la dirección iCal.",
        "zh": "无法读取日历。请检查网络和 iCal 地址。"},
    "Clic: apri in {app}": {"en": "Click: open in {app}", "fr": "Clic : ouvrir dans {app}",
                            "es": "Clic: abrir en {app}", "zh": "单击：在 {app} 中打开"},
    "Clic: togli il segnalibro": {"en": "Click: remove the bookmark", "fr": "Clic : retirer le repère",
                                  "es": "Clic: quitar el marcador", "zh": "单击：移除书签"},
    "Nomi nelle schede": {"en": "Tab labels", "fr": "Noms des onglets", "es": "Nombres de las pestañas",
                          "zh": "标签名称"},
    "Sigla": {"en": "Symbol", "fr": "Symbole", "es": "Símbolo", "zh": "代码"},
    "Materie prime": {"en": "Commodities", "fr": "Matières premières", "es": "Materias primas", "zh": "大宗商品"},
    "S&P 500 senza tech": {"en": "S&P 500 ex-tech", "fr": "S&P 500 hors tech", "es": "S&P 500 sin tecnología",
                           "zh": "标普500（不含科技）"},
    "Cina (Shanghai)": {"en": "China (Shanghai)", "fr": "Chine (Shanghai)", "es": "China (Shanghái)", "zh": "中国（上证）"},
    "Paesi emergenti": {"en": "Emerging markets", "fr": "Marchés émergents", "es": "Mercados emergentes",
                        "zh": "新兴市场"},
    "Nessun titolo scelto. Premi la rotella ⚙ e scegline uno in «Mercati».": {
        "en": "No instrument chosen. Press the ⚙ gear and pick one under “Markets”.",
        "fr": "Aucun titre choisi. Appuyez sur la roue ⚙ et choisissez-en un dans « Marchés ».",
        "es": "Ningún valor elegido. Pulsa la rueda ⚙ y elige uno en «Mercados».",
        "zh": "未选择任何品种。点击 ⚙ 齿轮，在“市场”中选择。"},
    "Fonte: {src}, aggiornato alle {time}": {"en": "Source: {src}, updated at {time}",
                                             "fr": "Source : {src}, mis à jour à {time}",
                                             "es": "Fuente: {src}, actualizado a las {time}",
                                             "zh": "来源：{src}，更新于 {time}"},
    "Non riesco a scaricare {name}. Controlla la connessione; riprovo tra 15 minuti.": {
        "en": "Can't download {name}. Check your connection; retrying in 15 minutes.",
        "fr": "Impossible de télécharger {name}. Vérifiez la connexion ; nouvel essai dans 15 minutes.",
        "es": "No puedo descargar {name}. Revisa la conexión; reintento en 15 minutos.",
        "zh": "无法下载 {name}。请检查网络；15 分钟后重试。"},

    # --- aggiornamenti e ripristino
    "Cerca aggiornamenti": {"en": "Check for updates", "fr": "Rechercher des mises à jour",
                            "es": "Buscar actualizaciones", "zh": "检查更新"},
    "Controlla se c’è una nuova versione su GitHub": {"en": "Check GitHub for a new version",
                                                      "fr": "Vérifier s’il existe une nouvelle version sur GitHub",
                                                      "es": "Comprobar si hay una nueva versión en GitHub",
                                                      "zh": "在 GitHub 上检查新版本"},
    "Ripristina impostazioni": {"en": "Restore settings", "fr": "Rétablir les réglages",
                                "es": "Restablecer ajustes", "zh": "恢复默认设置"},
    "Torna alle impostazioni predefinite (note, task e app restano)": {
        "en": "Go back to the default settings (notes, tasks and apps are kept)",
        "fr": "Revenir aux réglages par défaut (notes, tâches et apps sont conservées)",
        "es": "Volver a los ajustes predeterminados (notas, tareas y apps se conservan)",
        "zh": "恢复默认设置（保留便签、任务和应用）"},
    "Ripristinare le impostazioni predefinite?\nNote, task, app e calendari non vengono toccati.": {
        "en": "Restore the default settings?\nNotes, tasks, apps and calendars are not touched.",
        "fr": "Rétablir les réglages par défaut ?\nLes notes, tâches, apps et agendas ne sont pas modifiés.",
        "es": "¿Restablecer los ajustes predeterminados?\nNotas, tareas, apps y calendarios no se tocan.",
        "zh": "恢复默认设置？\n便签、任务、应用和日历不会改变。"},
    "Scarica e installa la nuova versione": {"en": "Download and install the new version",
                                             "fr": "Télécharger et installer la nouvelle version",
                                             "es": "Descargar e instalar la nueva versión", "zh": "下载并安装新版本"},
    "⬆ Aggiorna a {v}": {"en": "⬆ Update to {v}", "fr": "⬆ Mettre à jour vers {v}", "es": "⬆ Actualizar a {v}",
                         "zh": "⬆ 更新到 {v}"},
    "Hai già l’ultima versione ({v}).": {"en": "You already have the latest version ({v}).",
                                         "fr": "Vous avez déjà la dernière version ({v}).",
                                         "es": "Ya tienes la última versión ({v}).", "zh": "已是最新版本（{v}）。"},
    "Non riesco a controllare gli aggiornamenti.": {"en": "Can't check for updates.",
                                                    "fr": "Impossible de vérifier les mises à jour.",
                                                    "es": "No puedo comprobar las actualizaciones.", "zh": "无法检查更新。"},
    "Scaricare e installare {app} {v}? Il programma si riavvia da solo.": {
        "en": "Download and install {app} {v}? The app restarts by itself.",
        "fr": "Télécharger et installer {app} {v} ? L’app redémarre toute seule.",
        "es": "¿Descargar e instalar {app} {v}? La app se reinicia sola.",
        "zh": "下载并安装 {app} {v}？程序会自动重启。"},
    "Questa è una build personalizzata: gli aggiornamenti automatici sono disattivati.": {
        "en": "This is a custom build: automatic updates are turned off.",
        "fr": "Ceci est une version personnalisée : les mises à jour automatiques sont désactivées.",
        "es": "Esta es una versión personalizada: las actualizaciones automáticas están desactivadas.",
        "zh": "这是自行编译的版本：已关闭自动更新。"},
    "Scarico…": {"en": "Downloading…", "fr": "Téléchargement…", "es": "Descargando…", "zh": "正在下载…"},
    "Aggiornamento non riuscito.": {"en": "Update failed.", "fr": "Échec de la mise à jour.",
                                    "es": "La actualización falló.", "zh": "更新失败。"},
    "Download incompleto.": {"en": "Incomplete download.", "fr": "Téléchargement incomplet.",
                             "es": "Descarga incompleta.", "zh": "下载不完整。"},

    # --- calendario
    "Modifica": {"en": "Edit", "fr": "Modifier", "es": "Editar", "zh": "编辑"},
    "Nessuna pagina web disponibile per questo evento.": {
        "en": "No web page is available for this event.", "fr": "Aucune page web pour cet événement.",
        "es": "No hay una página web para este evento.", "zh": "此活动没有可用的网页。"},
    "Il calendario di questo evento è in sola lettura.": {
        "en": "This event’s calendar is read-only.", "fr": "L’agenda de cet événement est en lecture seule.",
        "es": "El calendario de este evento es de solo lectura.", "zh": "此活动的日历为只读。"},
    "Vuoi eliminare anche le occorrenze successive?": {
        "en": "Delete the following occurrences as well?", "fr": "Supprimer aussi les occurrences suivantes ?",
        "es": "¿Eliminar también las repeticiones siguientes?", "zh": "也删除后续重复活动吗？"},
    "Eliminare questo evento?": {
        "en": "Delete this event?", "fr": "Supprimer cet événement ?",
        "es": "¿Eliminar este evento?", "zh": "删除此活动吗？"},
    "Completa l’eliminazione nel calendario web con la stessa scelta.": {
        "en": "Use the same option in the web calendar to complete the deletion.",
        "fr": "Choisissez la même option dans l’agenda web pour terminer la suppression.",
        "es": "Elige la misma opción en el calendario web para completar la eliminación.",
        "zh": "请在网页日历中选择同一选项以完成删除。"},
    "Solo questo evento": {"en": "Only this event", "fr": "Cet événement uniquement",
                           "es": "Solo este evento", "zh": "仅此活动"},
    "Questo e i successivi": {"en": "This and following events", "fr": "Cet événement et les suivants",
                             "es": "Este evento y los siguientes", "zh": "此活动及后续活动"},
    "L’eliminazione diretta non è disponibile per questo evento.": {
        "en": "Direct deletion is unavailable for this event.",
        "fr": "La suppression directe est indisponible pour cet événement.",
        "es": "La eliminación directa no está disponible para este evento.", "zh": "无法直接删除此活动。"},
    "Nel calendario web scegli «{scope}».": {
        "en": "Choose “{scope}” in the web calendar.", "fr": "Choisissez « {scope} » dans l’agenda web.",
        "es": "Elige «{scope}» en el calendario web.", "zh": "请在网页日历中选择“{scope}”。"},
    "Apri il calendario web": {"en": "Open web calendar", "fr": "Ouvrir l’agenda web",
                              "es": "Abrir el calendario web", "zh": "打开网页日历"},
    "Calendario": {"en": "Calendar", "fr": "Calendrier", "es": "Calendario", "zh": "日历"},
    "Nuovo evento in Google Calendar": {"en": "New event in Google Calendar",
                                        "fr": "Nouvel événement dans Google Agenda",
                                        "es": "Nuevo evento en Google Calendar", "zh": "在 Google 日历中新建活动"},
    "Per vedere i tuoi eventi premi la rotella <b>⚙</b> in alto e poi <b>Collega Google Calendar</b>.": {
        "en": "To see your events press the <b>⚙</b> gear at the top, then <b>Connect Google Calendar</b>.",
        "fr": "Pour voir vos événements, appuyez sur la roue <b>⚙</b> en haut, puis <b>Connecter Google Agenda</b>.",
        "es": "Para ver tus eventos pulsa el engranaje <b>⚙</b> arriba y luego <b>Conectar Google Calendar</b>.",
        "zh": "要查看活动，请点击顶部的 <b>⚙</b>，然后选择<b>连接 Google 日历</b>。"},
    "Collega Google Calendar": {"en": "Connect Google Calendar", "fr": "Connecter Google Agenda",
                                "es": "Conectar Google Calendar", "zh": "连接 Google 日历"},
    "ISTRUZIONI_ICAL": {
        "it": "Su calendar.google.com apri Impostazioni, scegli il calendario a sinistra,\n"
              "vai su «Integra calendario» e copia «Indirizzo segreto in formato iCal».\n"
              "Incollalo qui sotto. Per più calendari, un indirizzo per riga.\n"
              "L’indirizzo è privato: chi lo ha può leggere il calendario.",
        "en": "On calendar.google.com open Settings, pick the calendar on the left,\n"
              "go to “Integrate calendar” and copy “Secret address in iCal format”.\n"
              "Paste it below. For several calendars, one address per line.\n"
              "The address is private: anyone who has it can read the calendar.",
        "fr": "Sur calendar.google.com, ouvrez Paramètres, choisissez l’agenda à gauche,\n"
              "allez dans « Intégrer l’agenda » et copiez « Adresse secrète au format iCal ».\n"
              "Collez-la ci-dessous. Pour plusieurs agendas, une adresse par ligne.\n"
              "L’adresse est privée : quiconque la possède peut lire l’agenda.",
        "es": "En calendar.google.com abre Configuración, elige el calendario a la izquierda,\n"
              "ve a «Integrar el calendario» y copia «Dirección secreta en formato iCal».\n"
              "Pégala abajo. Para varios calendarios, una dirección por línea.\n"
              "La dirección es privada: quien la tenga puede leer el calendario.",
        "zh": "在 calendar.google.com 打开“设置”，在左侧选择日历，\n"
              "进入“集成日历”，复制“iCal 格式的私密地址”。\n"
              "粘贴到下面。多个日历请每行一个地址。\n"
              "该地址是私密的：拥有它的人都能读取你的日历。"},
    "{n} calendari non raggiungibili": {"en": "{n} calendars unreachable", "fr": "{n} agendas inaccessibles",
                                        "es": "{n} calendarios inaccesibles", "zh": "{n} 个日历无法访问"},
    "Sincronizzato alle {time}": {"en": "Synced at {time}", "fr": "Synchronisé à {time}",
                                  "es": "Sincronizado a las {time}", "zh": "同步于 {time}"},
    "Non riesco a leggere il calendario. Controlla la connessione e l’indirizzo iCal (⚙ → <b>Collega Google Calendar</b>). Dettaglio: ": {
        "en": "Can't read the calendar. Check your connection and the iCal address (⚙ → <b>Connect Google Calendar</b>). Details: ",
        "fr": "Impossible de lire l’agenda. Vérifiez la connexion et l’adresse iCal (⚙ → <b>Connecter Google Agenda</b>). Détail : ",
        "es": "No puedo leer el calendario. Revisa la conexión y la dirección iCal (⚙ → <b>Conectar Google Calendar</b>). Detalle: ",
        "zh": "无法读取日历。请检查网络和 iCal 地址（⚙ → <b>连接 Google 日历</b>）。详情："},
    "Niente in programma.": {"en": "Nothing planned.", "fr": "Rien de prévu.", "es": "Nada previsto.", "zh": "暂无安排。"},
    "task": {"en": "task", "fr": "tâche", "es": "tarea", "zh": "任务"},

    # --- task
    "Task": {"en": "Tasks", "fr": "Tâches", "es": "Tareas", "zh": "任务"},
    "Cosa devi fare?": {"en": "What do you need to do?", "fr": "Que devez-vous faire ?", "es": "¿Qué tienes que hacer?",
                        "zh": "要做什么？"},
    "Aggiungi il task": {"en": "Add the task", "fr": "Ajouter la tâche", "es": "Añadir la tarea", "zh": "添加任务"},
    "entro": {"en": "due", "fr": "avant le", "es": "para", "zh": "截止"},
    "Pulisci": {"en": "Clear", "fr": "Nettoyer", "es": "Limpiar", "zh": "清理"},
    "Togli i task completati": {"en": "Remove completed tasks", "fr": "Retirer les tâches terminées",
                                "es": "Quitar las tareas completadas", "zh": "移除已完成的任务"},
    "oggi": {"en": "today", "fr": "aujourd’hui", "es": "hoy", "zh": "今天"},
    "entro il {date}": {"en": "due {date}", "fr": "avant le {date}", "es": "para el {date}", "zh": "{date} 截止"},
    "Nessun task. Scrivine uno qui sopra e premi Invio.": {
        "en": "No tasks. Type one above and press Enter.", "fr": "Aucune tâche. Écrivez-en une ci-dessus et appuyez sur Entrée.",
        "es": "No hay tareas. Escribe una arriba y pulsa Intro.", "zh": "没有任务。在上方输入并按回车。"},
    "Non riesco a leggere le tue impostazioni (il file è bloccato da un altro programma). "
    "Per non perderle, finché non riavvii SiDD le modifiche non verranno salvate.": {
        "en": "I can't read your settings (the file is locked by another program). To keep them safe, "
              "changes won't be saved until you restart SiDD.",
        "fr": "Impossible de lire vos réglages (le fichier est bloqué par un autre programme). Pour les protéger, "
              "les modifications ne seront pas enregistrées avant le redémarrage de SiDD.",
        "es": "No puedo leer tus ajustes (otro programa tiene el archivo bloqueado). Para no perderlos, "
              "los cambios no se guardarán hasta que reinicies SiDD.",
        "zh": "无法读取你的设置（文件被其他程序锁定）。为避免丢失，在重启 SiDD 之前不会保存更改。"},
    "Chiudi SiDD": {"en": "Close SiDD", "fr": "Fermer SiDD", "es": "Cerrar SiDD", "zh": "关闭 SiDD"},
    "tutti i giorni": {"en": "every day", "fr": "tous les jours", "es": "todos los días", "zh": "每天"},
    "{n} volte": {"en": "{n} times", "fr": "{n} fois", "es": "{n} veces", "zh": "{n} 次"},
    "orari diversi": {"en": "different times", "fr": "horaires variés", "es": "horarios distintos", "zh": "时间不同"},
    "Collega un calendario dalle impostazioni ⚙.": {
        "en": "Connect a calendar in settings ⚙.", "fr": "Connectez un agenda dans les réglages ⚙.",
        "es": "Conecta un calendario en los ajustes ⚙.", "zh": "在设置 ⚙ 中连接日历。"},
    "Questa settimana": {"en": "This week", "fr": "Cette semaine", "es": "Esta semana", "zh": "本周"},
    "{n} da fare": {"en": "{n} to do", "fr": "{n} à faire", "es": "{n} pendientes", "zh": "{n} 项待办"},
    "Modifica testo…": {"en": "Edit text…", "fr": "Modifier le texte…", "es": "Editar texto…", "zh": "编辑文本…"},
    "Aggiungi a Google Calendar": {"en": "Add to Google Calendar", "fr": "Ajouter à Google Agenda",
                                   "es": "Añadir a Google Calendar", "zh": "添加到 Google 日历"},
    "Modifica task": {"en": "Edit task", "fr": "Modifier la tâche", "es": "Editar tarea", "zh": "编辑任务"},
    "Testo:": {"en": "Text:", "fr": "Texte :", "es": "Texto:", "zh": "文本："},

    # --- note
    "Note": {"en": "Notes", "fr": "Notes", "es": "Notas", "zh": "便签"},
    "Scrivi qui…": {"en": "Write here…", "fr": "Écrivez ici…", "es": "Escribe aquí…", "zh": "在此输入…"},
    "+ Nota": {"en": "+ Note", "fr": "+ Note", "es": "+ Nota", "zh": "+ 便签"},
    "Nuova nota": {"en": "New note", "fr": "Nouvelle note", "es": "Nueva nota", "zh": "新便签"},
    "La bacheca è vuota. Premi «+ Nota» per attaccarne una.": {
        "en": "The board is empty. Press “+ Note” to pin one.", "fr": "Le tableau est vide. Appuyez sur « + Note » pour en épingler une.",
        "es": "El tablón está vacío. Pulsa «+ Nota» para añadir una.", "zh": "便签板是空的。点击“+ 便签”添加。"},
    "Eliminare questa nota?": {"en": "Delete this note?", "fr": "Supprimer cette note ?", "es": "¿Eliminar esta nota?",
                               "zh": "删除这条便签？"},
    "giallo": {"en": "yellow", "fr": "jaune", "es": "amarillo", "zh": "黄色"},
    "rosa": {"en": "pink", "fr": "rose", "es": "rosa", "zh": "粉色"},
    "menta": {"en": "mint", "fr": "menthe", "es": "menta", "zh": "薄荷绿"},
    "azzurro": {"en": "blue", "fr": "bleu", "es": "azul", "zh": "蓝色"},

    # --- impostazioni
    "Impostazioni": {"en": "Settings", "fr": "Réglages", "es": "Ajustes", "zh": "设置"},
    "Fine": {"en": "Done", "fr": "OK", "es": "Listo", "zh": "完成"},
    "Esci dalla modalità configurazione": {"en": "Leave configuration mode", "fr": "Quitter le mode configuration",
                                           "es": "Salir del modo configuración", "zh": "退出配置模式"},
    "Resta sul desktop, sotto le altre finestre": {"en": "Stay on the desktop, below other windows",
                                                   "fr": "Rester sur le bureau, sous les autres fenêtres",
                                                   "es": "Quedarse en el escritorio, bajo las demás ventanas",
                                                   "zh": "停留在桌面，位于其他窗口下方"},
    "Apri all’avvio del computer": {"en": "Open when the computer starts", "fr": "Ouvrir au démarrage de l’ordinateur",
                                    "es": "Abrir al iniciar el equipo", "zh": "开机时自动打开"},
    "Lato dello schermo": {"en": "Screen side", "fr": "Côté de l’écran", "es": "Lado de la pantalla", "zh": "屏幕位置"},
    "Sinistra": {"en": "Left", "fr": "Gauche", "es": "Izquierda", "zh": "左侧"},
    "Destra": {"en": "Right", "fr": "Droite", "es": "Derecha", "zh": "右侧"},
    "Aspetto": {"en": "Appearance", "fr": "Apparence", "es": "Apariencia", "zh": "外观"},
    "Scuro": {"en": "Dark", "fr": "Sombre", "es": "Oscuro", "zh": "深色"},
    "Chiaro": {"en": "Light", "fr": "Clair", "es": "Claro", "zh": "浅色"},
    "Vetro": {"en": "Glass", "fr": "Verre", "es": "Cristal", "zh": "毛玻璃"},
    "Lingua": {"en": "Language", "fr": "Langue", "es": "Idioma", "zh": "语言"},
    "Pannelli visibili": {"en": "Visible panels", "fr": "Panneaux visibles", "es": "Paneles visibles", "zh": "显示的面板"},
    "App predefinite": {"en": "Built-in apps", "fr": "Apps intégrées", "es": "Apps integradas", "zh": "内置应用"},
    "Musica preferita": {"en": "Favourite music app", "fr": "App musicale préférée", "es": "App de música favorita",
                         "zh": "常用音乐应用"},
    "Nessuna": {"en": "None", "fr": "Aucune", "es": "Ninguna", "zh": "无"},
    "Nessuno": {"en": "None", "fr": "Aucun", "es": "Ninguno", "zh": "无"},
    "Assistente IA preferito": {"en": "Favourite AI assistant", "fr": "Assistant IA préféré",
                                "es": "Asistente de IA favorito", "zh": "常用 AI 助手"},
    "Altro": {"en": "Other", "fr": "Autres", "es": "Otros", "zh": "其他"},
    "Imposta i calendari Google": {"en": "Set up Google calendars", "fr": "Configurer les agendas Google",
                                   "es": "Configurar los calendarios de Google", "zh": "设置 Google 日历"},
    "Cartella dati": {"en": "Data folder", "fr": "Dossier des données", "es": "Carpeta de datos", "zh": "数据文件夹"},
    "Apri la cartella dei dati": {"en": "Open the data folder", "fr": "Ouvrir le dossier des données",
                                  "es": "Abrir la carpeta de datos", "zh": "打开数据文件夹"},
    "Chiudi la dashboard": {"en": "Quit the dashboard", "fr": "Quitter le tableau de bord", "es": "Cerrar el panel",
                            "zh": "退出仪表板"},
    "Chiude il programma": {"en": "Closes the program", "fr": "Ferme le programme", "es": "Cierra el programa",
                            "zh": "关闭程序"},
    "Modalità configurazione: aggiungi app e cambia le impostazioni": {
        "en": "Configuration mode: add apps and change settings", "fr": "Mode configuration : ajouter des apps et modifier les réglages",
        "es": "Modo configuración: añade apps y cambia los ajustes", "zh": "配置模式：添加应用并修改设置"},
    "Riduci a icona": {"en": "Minimize", "fr": "Réduire", "es": "Minimizar", "zh": "最小化"},
    "Non riesco a cambiare l’avvio automatico.": {"en": "Can't change the startup setting.",
                                                  "fr": "Impossible de modifier le démarrage automatique.",
                                                  "es": "No puedo cambiar el inicio automático.", "zh": "无法更改开机启动设置。"},

    # --- meteo
    "Meteo": {"en": "Weather", "fr": "Météo", "es": "Tiempo", "zh": "天气"},
    "Sereno": {"en": "Clear", "fr": "Dégagé", "es": "Despejado", "zh": "晴"},
    "Poco nuvoloso": {"en": "Mostly clear", "fr": "Peu nuageux", "es": "Poco nuboso", "zh": "少云"},
    "Parzialmente nuvoloso": {"en": "Partly cloudy", "fr": "Partiellement nuageux", "es": "Parcialmente nuboso",
                              "zh": "多云"},
    "Coperto": {"en": "Overcast", "fr": "Couvert", "es": "Cubierto", "zh": "阴"},
    "Nebbia": {"en": "Fog", "fr": "Brouillard", "es": "Niebla", "zh": "雾"},
    "Pioggerella": {"en": "Drizzle", "fr": "Bruine", "es": "Llovizna", "zh": "毛毛雨"},
    "Pioggia": {"en": "Rain", "fr": "Pluie", "es": "Lluvia", "zh": "雨"},
    "Neve": {"en": "Snow", "fr": "Neige", "es": "Nieve", "zh": "雪"},
    "Rovesci": {"en": "Showers", "fr": "Averses", "es": "Chubascos", "zh": "阵雨"},
    "Rovesci di neve": {"en": "Snow showers", "fr": "Averses de neige", "es": "Chubascos de nieve", "zh": "阵雪"},
    "Temporale": {"en": "Thunderstorm", "fr": "Orage", "es": "Tormenta", "zh": "雷暴"},
    "Oggi": {"en": "Today", "fr": "Auj.", "es": "Hoy", "zh": "今天"},
    "pioggia": {"en": "rain", "fr": "pluie", "es": "lluvia", "zh": "降雨"},
    "Percepita {t}° · vento {w} km/h · umidità {h}%": {
        "en": "Feels like {t}° · wind {w} km/h · humidity {h}%",
        "fr": "Ressenti {t}° · vent {w} km/h · humidité {h} %",
        "es": "Sensación {t}° · viento {w} km/h · humedad {h}%",
        "zh": "体感 {t}° · 风速 {w} km/h · 湿度 {h}%"},
    "Non riesco a scaricare il meteo. Riprovo tra 30 minuti.": {
        "en": "Can't download the weather. Retrying in 30 minutes.",
        "fr": "Impossible de télécharger la météo. Nouvel essai dans 30 minutes.",
        "es": "No puedo descargar el tiempo. Reintento en 30 minutos.", "zh": "无法获取天气。30 分钟后重试。"},
    "Imposta la tua località: premi la rotella ⚙ in alto, sezione «Meteo».": {
        "en": "Set your location: press the ⚙ gear at the top, “Weather” section.",
        "fr": "Choisissez votre lieu : roue ⚙ en haut, section « Météo ».",
        "es": "Elige tu ubicación: pulsa la rueda ⚙ arriba, sección «Tiempo».",
        "zh": "设置你的位置：点击顶部 ⚙ 齿轮，“天气”部分。"},
    "Nessuna località": {"en": "No location", "fr": "Aucun lieu", "es": "Sin ubicación", "zh": "未设置位置"},
    "Cambia località…": {"en": "Change location…", "fr": "Changer de lieu…", "es": "Cambiar ubicación…",
                         "zh": "更改位置…"},
    "Cerca la tua città": {"en": "Search for your city", "fr": "Cherchez votre ville", "es": "Busca tu ciudad",
                           "zh": "搜索你的城市"},
    "Città o località:": {"en": "City or place:", "fr": "Ville ou lieu :", "es": "Ciudad o lugar:", "zh": "城市或地点："},
    "Non trovo «{name}».": {"en": "Can't find “{name}”.", "fr": "« {name} » introuvable.",
                            "es": "No encuentro «{name}».", "zh": "找不到“{name}”。"},
    "Quale intendi?": {"en": "Which one?", "fr": "Lequel ?", "es": "¿Cuál?", "zh": "是哪一个？"},
    "Non riesco a cercare la località.": {"en": "Can't search for the location.",
                                          "fr": "Impossible de chercher le lieu.",
                                          "es": "No puedo buscar la ubicación.", "zh": "无法搜索位置。"},

    # --- scorciatoia
    "Scorciatoia da tastiera": {"en": "Keyboard shortcut", "fr": "Raccourci clavier", "es": "Atajo de teclado",
                                "zh": "快捷键"},
    "Mostra / nascondi la dashboard": {"en": "Show / hide the dashboard", "fr": "Afficher / masquer le tableau de bord",
                                       "es": "Mostrar / ocultar el panel", "zh": "显示 / 隐藏仪表板"},
    "Disattiva la scorciatoia": {"en": "Turn the shortcut off", "fr": "Désactiver le raccourci",
                                 "es": "Desactivar el atajo", "zh": "关闭快捷键"},
    "Non posso usare questa combinazione: serve almeno Ctrl, Alt o Win più una lettera, un numero o un tasto F, e non deve essere già usata da un altro programma.": {
        "en": "Can't use this combination: it needs Ctrl, Alt or Win plus a letter, a number or an F key, and it must not be used by another program.",
        "fr": "Combinaison impossible : il faut Ctrl, Alt ou Win plus une lettre, un chiffre ou une touche F, non utilisée par un autre programme.",
        "es": "No puedo usar esta combinación: necesita Ctrl, Alt o Win más una letra, un número o una tecla F, y no debe usarla otro programa.",
        "zh": "无法使用此组合：需要 Ctrl、Alt 或 Win 加字母、数字或 F 键，且未被其他程序占用。"},

    # --- mercati personalizzati
    "+ Titolo": {"en": "+ Symbol", "fr": "+ Titre", "es": "+ Valor", "zh": "+ 品种"},
    "Aggiungi un titolo, un ETF, una valuta o una crypto": {
        "en": "Add a stock, an ETF, a currency or a crypto", "fr": "Ajouter une action, un ETF, une devise ou une crypto",
        "es": "Añade una acción, un ETF, una divisa o una cripto", "zh": "添加股票、ETF、货币或加密货币"},
    "Rimuovi {name}": {"en": "Remove {name}", "fr": "Retirer {name}", "es": "Quitar {name}", "zh": "移除 {name}"},
    "Nuovo titolo": {"en": "New symbol", "fr": "Nouveau titre", "es": "Nuevo valor", "zh": "新品种"},
    "Simbolo come su Yahoo Finance (es. AAPL, ENI.MI, EURUSD=X, ETH-USD, ^STOXX50E):": {
        "en": "Symbol as on Yahoo Finance (e.g. AAPL, ENI.MI, EURUSD=X, ETH-USD, ^STOXX50E):",
        "fr": "Symbole comme sur Yahoo Finance (ex. AAPL, ENI.MI, EURUSD=X, ETH-USD, ^STOXX50E) :",
        "es": "Símbolo como en Yahoo Finance (p. ej. AAPL, ENI.MI, EURUSD=X, ETH-USD, ^STOXX50E):",
        "zh": "Yahoo Finance 上的代码（如 AAPL、ENI.MI、EURUSD=X、ETH-USD、^STOXX50E）："},
    "Nome da mostrare:": {"en": "Display name:", "fr": "Nom affiché :", "es": "Nombre visible:", "zh": "显示名称："},
    "Non trovo il simbolo «{sym}» su Yahoo Finance.": {"en": "Can't find “{sym}” on Yahoo Finance.",
                                                       "fr": "Symbole « {sym} » introuvable sur Yahoo Finance.",
                                                       "es": "No encuentro «{sym}» en Yahoo Finance.",
                                                       "zh": "在 Yahoo Finance 上找不到“{sym}”。"},

    # --- segnalazione bug
    "Segnala un bug": {"en": "Report a bug", "fr": "Signaler un bug", "es": "Informar de un error", "zh": "报告问题"},
    "Scrivi cosa non funziona": {"en": "Tell us what doesn't work", "fr": "Dites-nous ce qui ne marche pas",
                                 "es": "Cuéntanos qué no funciona", "zh": "告诉我们哪里出了问题"},
    "Cosa non funziona? Descrivi cosa stavi facendo e cosa è successo.": {
        "en": "What doesn't work? Describe what you were doing and what happened.",
        "fr": "Qu’est-ce qui ne marche pas ? Décrivez ce que vous faisiez et ce qui s’est passé.",
        "es": "¿Qué no funciona? Describe qué estabas haciendo y qué pasó.",
        "zh": "哪里出了问题？请描述你当时在做什么以及发生了什么。"},
    "La tua email (facoltativa, per poterti rispondere)": {
        "en": "Your email (optional, so we can reply)", "fr": "Votre e-mail (facultatif, pour vous répondre)",
        "es": "Tu email (opcional, para poder responderte)", "zh": "你的邮箱（可选，便于回复）"},
    "Includi versione e sistema operativo": {"en": "Include version and operating system",
                                             "fr": "Inclure la version et le système",
                                             "es": "Incluir versión y sistema operativo", "zh": "附带版本和操作系统信息"},
    "La segnalazione arriva direttamente allo sviluppatore.": {
        "en": "The report goes straight to the developer.", "fr": "Le signalement arrive directement au développeur.",
        "es": "El informe llega directamente al desarrollador.", "zh": "报告会直接发送给开发者。"},
    "Si apre la pagina delle segnalazioni su GitHub (serve un account GitHub).": {
        "en": "The GitHub issues page opens (you need a GitHub account).",
        "fr": "La page des signalements GitHub s’ouvre (un compte GitHub est nécessaire).",
        "es": "Se abre la página de incidencias de GitHub (necesitas una cuenta de GitHub).",
        "zh": "将打开 GitHub 问题页面（需要 GitHub 账号）。"},
    "Invia": {"en": "Send", "fr": "Envoyer", "es": "Enviar", "zh": "发送"},
    "Annulla": {"en": "Cancel", "fr": "Annuler", "es": "Cancelar", "zh": "取消"},
    "Invio non riuscito. Apro la pagina delle segnalazioni su GitHub?": {
        "en": "Sending failed. Open the GitHub issues page instead?",
        "fr": "Échec de l’envoi. Ouvrir la page des signalements GitHub ?",
        "es": "No se pudo enviar. ¿Abro la página de incidencias de GitHub?", "zh": "发送失败。要打开 GitHub 问题页面吗？"},
    "Grazie! Segnalazione inviata.": {"en": "Thanks! Report sent.", "fr": "Merci ! Signalement envoyé.",
                                      "es": "¡Gracias! Informe enviado.", "zh": "谢谢！报告已发送。"},

    # --- pasti
    "Pasti": {"en": "Meals", "fr": "Repas", "es": "Comidas", "zh": "饮食"},
    "Piano": {"en": "Plan", "fr": "Menu", "es": "Plan", "zh": "计划"},
    "Spesa": {"en": "Shopping", "fr": "Courses", "es": "Compra", "zh": "购物清单"},
    "Colazione": {"en": "Breakfast", "fr": "Petit-déjeuner", "es": "Desayuno", "zh": "早餐"},
    "Pranzo": {"en": "Lunch", "fr": "Déjeuner", "es": "Comida", "zh": "午餐"},
    "Spuntino": {"en": "Snack", "fr": "Collation", "es": "Tentempié", "zh": "加餐"},
    "Cena": {"en": "Dinner", "fr": "Dîner", "es": "Cena", "zh": "晚餐"},
    "Verdura": {"en": "Vegetables", "fr": "Légumes", "es": "Verdura", "zh": "蔬菜"},
    "Frutta": {"en": "Fruit", "fr": "Fruits", "es": "Fruta", "zh": "水果"},
    "Carne e pesce": {"en": "Meat and fish", "fr": "Viande et poisson", "es": "Carne y pescado", "zh": "肉类和鱼"},
    "Frigo": {"en": "Fridge", "fr": "Frais", "es": "Nevera", "zh": "冷藏"},
    "Dispensa": {"en": "Pantry", "fr": "Épicerie", "es": "Despensa", "zh": "干货"},
    "Surgelati": {"en": "Frozen", "fr": "Surgelés", "es": "Congelados", "zh": "冷冻"},
    "Pasto": {"en": "Meal", "fr": "Repas", "es": "Comida", "zh": "餐"},
    "Pasto libero": {"en": "Free meal", "fr": "Repas libre", "es": "Comida libre", "zh": "自由餐"},
    "Pasto libero (non entra nella spesa)": {"en": "Free meal (not in the shopping list)",
                                             "fr": "Repas libre (hors liste de courses)",
                                             "es": "Comida libre (no entra en la compra)", "zh": "自由餐（不计入购物清单）"},
    "Piatto (es. Riso con verdure al forno)": {"en": "Dish (e.g. Rice with roasted vegetables)",
                                               "fr": "Plat (ex. Riz aux légumes rôtis)",
                                               "es": "Plato (p. ej. Arroz con verduras al horno)",
                                               "zh": "菜品（例如：烤蔬菜米饭）"},
    "Ingrediente": {"en": "Ingredient", "fr": "Ingrédient", "es": "Ingrediente", "zh": "食材"},
    "Quantità": {"en": "Amount", "fr": "Quantité", "es": "Cantidad", "zh": "数量"},
    "Unità": {"en": "Unit", "fr": "Unité", "es": "Unidad", "zh": "单位"},
    "Reparto": {"en": "Aisle", "fr": "Rayon", "es": "Sección", "zh": "区域"},
    "prep.": {"en": "prep.", "fr": "prép.", "es": "prep.", "zh": "预制"},
    "+ Ingrediente": {"en": "+ Ingredient", "fr": "+ Ingrédient", "es": "+ Ingrediente", "zh": "+ 食材"},
    "Aggiungi una riga": {"en": "Add a row", "fr": "Ajouter une ligne", "es": "Añadir una fila", "zh": "添加一行"},
    "Rimuovi riga": {"en": "Remove row", "fr": "Supprimer la ligne", "es": "Quitar fila", "zh": "删除行"},
    "Togli l'ingrediente selezionato": {"en": "Remove the selected ingredient",
                                        "fr": "Retirer l’ingrédient sélectionné",
                                        "es": "Quitar el ingrediente seleccionado", "zh": "删除选中的食材"},
    "Salva": {"en": "Save", "fr": "Enregistrer", "es": "Guardar", "zh": "保存"},
    "Scegli almeno un giorno.": {"en": "Pick at least one day.", "fr": "Choisissez au moins un jour.",
                                 "es": "Elige al menos un día.", "zh": "请至少选择一天。"},
    "Preparazioni del weekend": {"en": "Weekend prep", "fr": "Préparations du week-end",
                                 "es": "Preparaciones del fin de semana", "zh": "周末预制"},
    "Preparazioni del weekend…": {"en": "Weekend prep…", "fr": "Préparations du week-end…",
                                  "es": "Preparaciones del fin de semana…", "zh": "周末预制…"},
    "Quello che cucini in anticipo (legumi, ragù…): va in spesa una volta sola. Nei pasti segna «prep.» sugli ingredienti che ne vengono.": {
        "en": "What you cook ahead (pulses, meat sauce…): it goes on the shopping list once. In the meals, tick “prep.” on the ingredients that come from it.",
        "fr": "Ce que vous cuisinez à l’avance (légumineuses, sauce…) : une seule fois dans les courses. Dans les repas, cochez « prép. » sur les ingrédients qui en viennent.",
        "es": "Lo que cocinas por adelantado (legumbres, ragú…): entra en la compra una sola vez. En las comidas marca «prep.» en los ingredientes que salen de ahí.",
        "zh": "提前做好的东西（豆类、肉酱…）只计入一次购物清单。在餐食中，给来自预制的食材勾选“预制”。"},
    "Viene dalle preparazioni del weekend: non va in spesa": {
        "en": "Comes from the weekend prep: not on the shopping list",
        "fr": "Vient des préparations du week-end : hors liste de courses",
        "es": "Sale de las preparaciones del fin de semana: no entra en la compra", "zh": "来自周末预制：不计入购物清单"},
    "Dalle preparazioni del weekend: {items}": {"en": "From the weekend prep: {items}",
                                                "fr": "Des préparations du week-end : {items}",
                                                "es": "De las preparaciones del fin de semana: {items}",
                                                "zh": "来自周末预制：{items}"},
    "Non entra nella spesa": {"en": "Not on the shopping list", "fr": "Hors liste de courses",
                              "es": "No entra en la compra", "zh": "不计入购物清单"},
    "Porzioni: {names}": {"en": "Portions: {names}", "fr": "Portions : {names}", "es": "Raciones: {names}",
                          "zh": "份量：{names}"},
    "Doppio clic per modificare": {"en": "Double-click to edit", "fr": "Double-cliquez pour modifier",
                                   "es": "Doble clic para editar", "zh": "双击编辑"},
    "Vale per: {days}": {"en": "On: {days}", "fr": "Pour : {days}", "es": "Para: {days}", "zh": "适用于：{days}"},
    "Aggiungi un pasto a questo giorno": {"en": "Add a meal to this day", "fr": "Ajouter un repas à ce jour",
                                          "es": "Añadir una comida a este día", "zh": "为这一天添加一餐"},
    "Nessun piano. Premi + per aggiungere un pasto.": {"en": "No plan yet. Press + to add a meal.",
                                                       "fr": "Aucun menu. Appuyez sur + pour ajouter un repas.",
                                                       "es": "Sin plan. Pulsa + para añadir una comida.",
                                                       "zh": "还没有计划。按 + 添加一餐。"},
    "Niente in programma per questo giorno.": {"en": "Nothing planned for this day.",
                                               "fr": "Rien de prévu ce jour-là.",
                                               "es": "Nada previsto para este día.", "zh": "这一天没有安排。"},
    "Modifica…": {"en": "Edit…", "fr": "Modifier…", "es": "Editar…", "zh": "编辑…"},
    "Nuovo pasto…": {"en": "New meal…", "fr": "Nouveau repas…", "es": "Nueva comida…", "zh": "新的一餐…"},
    "Togli solo da questo giorno": {"en": "Remove from this day only", "fr": "Retirer de ce jour seulement",
                                    "es": "Quitar solo de este día", "zh": "仅从这一天移除"},
    "Eliminare «{dish}»?": {"en": "Delete “{dish}”?", "fr": "Supprimer « {dish} » ?", "es": "¿Eliminar «{dish}»?",
                            "zh": "删除“{dish}”？"},
    "Copia": {"en": "Copy", "fr": "Copier", "es": "Copiar", "zh": "复制"},
    "Copia la lista negli appunti": {"en": "Copy the list to the clipboard", "fr": "Copier la liste",
                                     "es": "Copiar la lista al portapapeles", "zh": "将清单复制到剪贴板"},
    "Copiata negli appunti": {"en": "Copied to the clipboard", "fr": "Copiée dans le presse-papiers",
                              "es": "Copiada al portapapeles", "zh": "已复制到剪贴板"},
    "In una nota": {"en": "To a note", "fr": "Dans une note", "es": "En una nota", "zh": "写入便签"},
    "Scrivi la lista in una nota «Spesa»": {"en": "Write the list in a “Shopping” note",
                                            "fr": "Écrire la liste dans une note « Courses »",
                                            "es": "Escribir la lista en una nota «Compra»",
                                            "zh": "把清单写进“购物清单”便签"},
    "Scritta nella nota «{title}»": {"en": "Written in the “{title}” note", "fr": "Écrite dans la note « {title} »",
                                     "es": "Escrita en la nota «{title}»", "zh": "已写入“{title}”便签"},
    "Spunta quello che hai già in casa: esce dalla lista": {
        "en": "Tick what you already have at home: it leaves the list",
        "fr": "Cochez ce que vous avez déjà : il sort de la liste",
        "es": "Marca lo que ya tienes en casa: sale de la lista", "zh": "勾选家里已有的东西：它会从清单中移除"},
    "{n} da comprare": {"en": "{n} to buy", "fr": "{n} à acheter", "es": "{n} por comprar", "zh": "要买 {n} 样"},
    "conf. da": {"en": "pack of", "fr": "paquet de", "es": "paquete de", "zh": "包装"},
    "La spesa si calcola dal piano: aggiungi qualche pasto.": {
        "en": "The shopping list comes from the plan: add some meals.",
        "fr": "Les courses sont calculées à partir du menu : ajoutez des repas.",
        "es": "La compra se calcula a partir del plan: añade algunas comidas.", "zh": "购物清单根据计划生成：先添加一些餐食。"},
    "Persone": {"en": "People", "fr": "Personnes", "es": "Personas", "zh": "用餐人"},
    "Chi mangia (separati da virgola):": {"en": "Who eats (comma separated):",
                                          "fr": "Qui mange (séparés par des virgules) :",
                                          "es": "Quién come (separados por comas):", "zh": "用餐人（用逗号分隔）："},
    "Chi mangia: ognuno ha le sue porzioni": {"en": "Who eats: everyone has their own portions",
                                              "fr": "Qui mange : chacun a ses portions",
                                              "es": "Quién come: cada uno tiene sus raciones", "zh": "用餐人：每人有自己的份量"},
    "Cambia…": {"en": "Change…", "fr": "Modifier…", "es": "Cambiar…", "zh": "更改…"},
    "Legumi, ragù e altro che cucini in anticipo: vanno in spesa una volta sola": {
        "en": "Pulses, meat sauce and anything you cook ahead: on the shopping list once",
        "fr": "Légumineuses, sauce et tout ce que vous cuisinez à l’avance : une seule fois dans les courses",
        "es": "Legumbres, ragú y lo que cocinas por adelantado: entran en la compra una sola vez",
        "zh": "豆类、肉酱等提前做好的食物：只计入一次购物清单"},
    "Svuota piano": {"en": "Clear plan", "fr": "Vider le menu", "es": "Vaciar plan", "zh": "清空计划"},
    "Toglie tutti i pasti": {"en": "Removes every meal", "fr": "Retire tous les repas", "es": "Quita todas las comidas",
                             "zh": "删除所有餐食"},
    "Togliere tutti i pasti dal piano?": {"en": "Remove every meal from the plan?",
                                          "fr": "Retirer tous les repas du menu ?",
                                          "es": "¿Quitar todas las comidas del plan?", "zh": "从计划中删除所有餐食？"},
    "Doppio clic su un pasto per cambiarlo, tasto destro per le altre azioni. La spesa si ricalcola da sola.": {
        "en": "Double-click a meal to change it, right-click for more. The shopping list updates by itself.",
        "fr": "Double-cliquez sur un repas pour le modifier, clic droit pour le reste. Les courses se recalculent seules.",
        "es": "Doble clic en una comida para cambiarla, clic derecho para lo demás. La compra se recalcula sola.",
        "zh": "双击一餐进行修改，右键查看更多操作。购物清单会自动更新。"},

    # --- cibi da evitare
    "Cibi da evitare": {"en": "Foods to avoid", "fr": "Aliments à éviter", "es": "Alimentos a evitar",
                        "zh": "要避免的食物"},
    "Allergie e cibi che non vuoi nel piano: i pasti che li contengono vengono rifiutati, anche dagli agenti": {
        "en": "Allergies and foods you don't want in the plan: meals containing them are refused, agents included",
        "fr": "Allergies et aliments que vous ne voulez pas dans le plan : les repas qui en contiennent sont "
              "refusés, y compris par les agents",
        "es": "Alergias y alimentos que no quieres en el plan: las comidas que los contienen se rechazan, "
              "también por los agentes",
        "zh": "过敏原和不想出现在计划中的食物：含有这些食物的餐点会被拒绝，包括智能体的操作"},
    "Separati da virgola:": {"en": "Separated by commas:", "fr": "Séparés par des virgules :",
                             "es": "Separados por comas:", "zh": "用逗号分隔："},
    "Nella lista dei cibi da evitare: {foods}. Cambia il piatto o la lista (impostazioni → Pasti).": {
        "en": "On the foods-to-avoid list: {foods}. Change the dish or the list (settings → Meals).",
        "fr": "Dans la liste des aliments à éviter : {foods}. Changez le plat ou la liste (réglages → Repas).",
        "es": "En la lista de alimentos a evitar: {foods}. Cambia el plato o la lista (ajustes → Comidas).",
        "zh": "在要避免的食物列表中：{foods}。请更换菜品或修改列表（设置 → 餐食）。"},
    "Pasti già nel piano che li contengono: {meals}.": {
        "en": "Meals already in the plan that contain them: {meals}.",
        "fr": "Repas déjà dans le plan qui en contiennent : {meals}.",
        "es": "Comidas ya en el plan que los contienen: {meals}.", "zh": "计划中已有含这些食物的餐点：{meals}。"},

    # --- rotazione di due settimane
    "Settimana {n}": {"en": "Week {n}", "fr": "Semaine {n}", "es": "Semana {n}", "zh": "第 {n} 周"},
    "Settimana in corso": {"en": "Current week", "fr": "Semaine en cours", "es": "Semana en curso", "zh": "本周"},
    "Vedi la settimana {n}": {"en": "Show week {n}", "fr": "Voir la semaine {n}", "es": "Ver la semana {n}",
                              "zh": "查看第 {n} 周"},
    "MODIFICATO": {"en": "CHANGED", "fr": "MODIFIÉ", "es": "CAMBIADO", "zh": "已修改"},
    "Cambiato a mano per questo giorno": {
        "en": "Changed by hand for this day", "fr": "Modifié à la main pour ce jour",
        "es": "Cambiado a mano para este día", "zh": "仅此日手动修改"},
    "Settimana precedente": {"en": "Previous week", "fr": "Semaine précédente", "es": "Semana anterior",
                             "zh": "上一周"},
    "Settimana successiva": {"en": "Next week", "fr": "Semaine suivante", "es": "Semana siguiente", "zh": "下一周"},
    "Torna a oggi": {"en": "Back to today", "fr": "Revenir à aujourd'hui", "es": "Volver a hoy", "zh": "回到今天"},
    "Dal": {"en": "From", "fr": "Du", "es": "Del", "zh": "从"},
    "al": {"en": "to", "fr": "au", "es": "al", "zh": "到"},
    "tolto per questo giorno": {"en": "removed for this day", "fr": "retiré pour ce jour",
                                "es": "quitado para este día", "zh": "此日已移除"},
    "Ripristina": {"en": "Restore", "fr": "Rétablir", "es": "Restaurar", "zh": "恢复"},
    "Riporta questo pasto a quello del piano": {
        "en": "Back to what the plan says", "fr": "Revenir à ce que dit le plan",
        "es": "Volver a lo que dice el plan", "zh": "恢复为计划中的内容"},
    "La dieta comincia da: {meal}.": {
        "en": "The diet starts from: {meal}.", "fr": "Le régime commence par : {meal}.",
        "es": "La dieta empieza por: {meal}.", "zh": "饮食计划从{meal}开始。"},
    "Modifica solo questo giorno…": {"en": "Edit this day only…", "fr": "Modifier ce jour seulement…",
                                     "es": "Editar solo este día…", "zh": "仅修改此日…"},
    "Modifica nel modello…": {"en": "Edit in the plan…", "fr": "Modifier dans le plan…",
                              "es": "Editar en el plan…", "zh": "在计划中修改…"},
    "Nuovo pasto in questo giorno…": {"en": "New meal on this day…", "fr": "Nouveau repas ce jour…",
                                      "es": "Nueva comida este día…", "zh": "此日新增餐食…"},
    "Nuovo pasto nel modello…": {"en": "New meal in the plan…", "fr": "Nouveau repas dans le plan…",
                                 "es": "Nueva comida en el plan…", "zh": "在计划中新增餐食…"},
    "Riporta al modello": {"en": "Back to the plan", "fr": "Revenir au plan", "es": "Volver al plan",
                           "zh": "恢复为计划"},
    "Togli da questo giorno": {"en": "Remove from this day", "fr": "Retirer de ce jour",
                               "es": "Quitar de este día", "zh": "从此日移除"},
    "Elimina dal modello": {"en": "Delete from the plan", "fr": "Supprimer du plan", "es": "Eliminar del plan",
                            "zh": "从计划中删除"},
    "Totale giornata: {total} kcal": {
        "en": "Day total: {total} kcal", "fr": "Total du jour : {total} kcal", "es": "Total del día: {total} kcal",
        "zh": "全天合计：{total} kcal"},
    "parziale: {n} senza calorie": {
        "en": "partial: {n} without calories", "fr": "partiel : {n} sans calories",
        "es": "parcial: {n} sin calorías", "zh": "不完整：{n} 餐无热量"},
    "Secondo spuntino": {"en": "Late snack", "fr": "Collation du soir", "es": "Snack nocturno", "zh": "夜宵"},
    "PROSSIMO": {"en": "NEXT", "fr": "PROCHAIN", "es": "SIGUIENTE", "zh": "下一餐"},
    "La dieta comincia {day}: {meal}.": {
        "en": "The diet starts {day}: {meal}.", "fr": "Le régime commence {day} : {meal}.",
        "es": "La dieta empieza {day}: {meal}.", "zh": "饮食计划从{day}开始：{meal}。"},
    "non in corso": {"en": "not current", "fr": "pas en cours", "es": "no en curso", "zh": "非本周"},
    "Copia nella settimana {n}": {"en": "Copy to week {n}", "fr": "Copier dans la semaine {n}",
                                  "es": "Copiar a la semana {n}", "zh": "复制到第 {n} 周"},
    "Togliere tutti i pasti della settimana {n}?": {
        "en": "Remove all meals of week {n}?", "fr": "Retirer tous les repas de la semaine {n} ?",
        "es": "¿Quitar todas las comidas de la semana {n}?", "zh": "删除第 {n} 周的所有餐点？"},
    "Settimane del piano": {"en": "Weeks in the plan", "fr": "Semaines du plan", "es": "Semanas del plan",
                            "zh": "计划的周数"},
    "Con 2 settimane i due piani si alternano, una settimana ciascuno: la settimana in corso si calcola dalla data. "
    "La spesa, le preparazioni del weekend e «Svuota piano» valgono per la settimana che stai guardando.": {
        "en": "With 2 weeks the two plans alternate, one week each: the current week is worked out from the date. "
              "The shopping list, the weekend prep and \"Clear plan\" apply to the week you are looking at.",
        "fr": "Avec 2 semaines, les deux plans alternent, une semaine chacun : la semaine en cours se calcule "
              "d'après la date. La liste de courses, les préparations du week-end et « Vider le plan » valent pour "
              "la semaine affichée.",
        "es": "Con 2 semanas los dos planes se alternan, una semana cada uno: la semana en curso se calcula por la "
              "fecha. La lista de la compra, las preparaciones del fin de semana y «Vaciar plan» valen para la "
              "semana que estás viendo.",
        "zh": "选择 2 周时，两份计划每周轮换：当前是哪一周由日期自动计算。购物清单、周末备餐和“清空计划”都针对你正在查看的那一周。"},

    # --- carosello
    "Carosello": {"en": "Carousel", "fr": "Carrousel", "es": "Carrusel", "zh": "轮播"},
    "Caroselli": {"en": "Carousels", "fr": "Carrousels", "es": "Carruseles", "zh": "轮播"},
    "Tutti i caroselli": {"en": "All carousels", "fr": "Tous les carrousels", "es": "Todos los carruseles",
                          "zh": "所有轮播"},
    "+ Carosello": {"en": "+ Carousel", "fr": "+ Carrousel", "es": "+ Carrusel", "zh": "+ 轮播"},
    "Un altro pannello, su un'altra cartella": {"en": "Another panel, on another folder",
                                                "fr": "Un autre panneau, sur un autre dossier",
                                                "es": "Otro panel, con otra carpeta", "zh": "另一个面板，使用另一个文件夹"},
    "Togliere il carosello «{name}»?": {"en": "Remove the carousel “{name}”?", "fr": "Retirer le carrousel « {name} » ?",
                                         "es": "¿Quitar el carrusel «{name}»?", "zh": "移除轮播“{name}”？"},
    "Le sue {n} note vanno perse.": {"en": "Its {n} notes will be lost.", "fr": "Ses {n} notes seront perdues.",
                                     "es": "Se perderán sus {n} notas.", "zh": "其中的 {n} 条笔记将丢失。"},
    "Togli questo carosello (le sue note vanno perse)": {
        "en": "Remove this carousel (its notes are lost)", "fr": "Retirer ce carrousel (ses notes sont perdues)",
        "es": "Quitar este carrusel (se pierden sus notas)", "zh": "移除此轮播（其笔记将丢失）"},
    "Un file a caso della cartella": {"en": "A random file from the folder", "fr": "Un fichier au hasard du dossier",
                                      "es": "Un archivo al azar de la carpeta", "zh": "文件夹中的随机文件"},
    "Precedente": {"en": "Previous", "fr": "Précédent", "es": "Anterior", "zh": "上一个"},
    "Successiva": {"en": "Next", "fr": "Suivant", "es": "Siguiente", "zh": "下一个"},
    "Pausa": {"en": "Pause", "fr": "Pause", "es": "Pausa", "zh": "暂停"},
    "Riproduci": {"en": "Play", "fr": "Lecture", "es": "Reproducir", "zh": "播放"},
    "Una nota per questo file…": {"en": "A note for this file…", "fr": "Une note pour ce fichier…",
                                  "es": "Una nota para este archivo…", "zh": "为此文件写一条笔记…"},
    "Cerco foto e video…": {"en": "Looking for photos and videos…", "fr": "Recherche de photos et vidéos…",
                            "es": "Buscando fotos y vídeos…", "zh": "正在查找照片和视频…"},
    "Scegli una cartella di foto o video: ⚙ → Carosello.": {
        "en": "Choose a folder of photos or videos: ⚙ → Carousel.",
        "fr": "Choisissez un dossier de photos ou de vidéos : ⚙ → Carrousel.",
        "es": "Elige una carpeta de fotos o vídeos: ⚙ → Carrusel.", "zh": "选择照片或视频文件夹：⚙ → 轮播。"},
    "Nessuna foto o video in questa cartella.": {"en": "No photos or videos in this folder.",
                                                 "fr": "Aucune photo ni vidéo dans ce dossier.",
                                                 "es": "No hay fotos ni vídeos en esta carpeta.",
                                                 "zh": "此文件夹中没有照片或视频。"},
    "Non riesco a leggere la cartella": {"en": "Can't read the folder", "fr": "Impossible de lire le dossier",
                                         "es": "No puedo leer la carpeta", "zh": "无法读取文件夹"},
    "Cartella…": {"en": "Folder…", "fr": "Dossier…", "es": "Carpeta…", "zh": "文件夹…"},
    "Nessuna cartella": {"en": "No folder", "fr": "Aucun dossier", "es": "Ninguna carpeta", "zh": "没有文件夹"},
    "La cartella di foto o video da mostrare": {"en": "The folder of photos or videos to show",
                                                "fr": "Le dossier de photos ou vidéos à afficher",
                                                "es": "La carpeta de fotos o vídeos que mostrar",
                                                "zh": "要显示的照片或视频文件夹"},
    "Cartella del carosello": {"en": "Carousel folder", "fr": "Dossier du carrousel", "es": "Carpeta del carrusel",
                               "zh": "轮播文件夹"},
    "Cartella del nuovo carosello": {"en": "Folder for the new carousel", "fr": "Dossier du nouveau carrousel",
                                     "es": "Carpeta del nuevo carrusel", "zh": "新轮播的文件夹"},
    "Il titolo del pannello": {"en": "The panel's title", "fr": "Le titre du panneau", "es": "El título del panel",
                               "zh": "面板标题"},
    "Titolo del pannello (vuoto = nome della cartella):": {
        "en": "Panel title (empty = folder name):", "fr": "Titre du panneau (vide = nom du dossier) :",
        "es": "Título del panel (vacío = nombre de la carpeta):", "zh": "面板标题（留空 = 文件夹名）："},
    "Cambia ogni": {"en": "Change every", "fr": "Changer toutes les", "es": "Cambiar cada", "zh": "切换间隔"},
    "Mai": {"en": "Never", "fr": "Jamais", "es": "Nunca", "zh": "从不"},
    "Aspetto delle note": {"en": "Note style", "fr": "Style des notes", "es": "Estilo de las notas", "zh": "笔记样式"},
    "Carta": {"en": "Paper", "fr": "Papier", "es": "Papel", "zh": "纸张"},
    "Le note stanno di fianco a ogni foto e si vedono con la dashboard allargata (↔) o staccata (⛶).": {
        "en": "Notes sit beside each photo and show when the dashboard is widened (↔) or detached (⛶).",
        "fr": "Les notes sont à côté de chaque photo et s'affichent quand le tableau de bord est élargi (↔) "
              "ou détaché (⛶).",
        "es": "Las notas están junto a cada foto y se ven con el panel ensanchado (↔) o separado (⛶).",
        "zh": "笔记位于每张照片旁边，在仪表板加宽 (↔) 或分离 (⛶) 时显示。"},
    "Film": {"en": "Movies", "fr": "Films", "es": "Películas", "zh": "电影"},
    "Locandine ufficiali da Wikipedia per i video": {
        "en": "Official posters from Wikipedia for videos", "fr": "Affiches officielles de Wikipédia pour les vidéos",
        "es": "Carteles oficiales de Wikipedia para los vídeos", "zh": "为视频使用维基百科的官方海报"},
    "Cerca di nuovo le locandine": {"en": "Look up posters again", "fr": "Rechercher à nouveau les affiches",
                                    "es": "Buscar de nuevo los carteles", "zh": "重新查找海报"},
    "Dimentica le locandine salvate e quelle non trovate": {
        "en": "Forget saved posters and the ones not found", "fr": "Oublier les affiches enregistrées et introuvables",
        "es": "Olvidar los carteles guardados y los no encontrados", "zh": "清除已保存和未找到的海报记录"},
    "Il titolo del film, preso dal nome del file, viene cercato su Wikipedia.": {
        "en": "The movie title, taken from the file name, is looked up on Wikipedia.",
        "fr": "Le titre du film, tiré du nom du fichier, est recherché sur Wikipédia.",
        "es": "El título de la película, tomado del nombre del archivo, se busca en Wikipedia.",
        "zh": "从文件名中提取的电影标题会在维基百科上搜索。"},

    # --- più schermi
    "Schermo": {"en": "Screen", "fr": "Écran", "es": "Pantalla", "zh": "屏幕"},
    "Schermo {n}": {"en": "Screen {n}", "fr": "Écran {n}", "es": "Pantalla {n}", "zh": "屏幕 {n}"},
    "Principale": {"en": "Main", "fr": "Principal", "es": "Principal", "zh": "主屏幕"},
    "schermo principale": {"en": "main screen", "fr": "écran principal", "es": "pantalla principal", "zh": "主屏幕"},
    "Dove c'è il mouse": {"en": "Where the mouse is", "fr": "Là où est la souris", "es": "Donde está el ratón",
                          "zh": "鼠标所在处"},
    "Con la scorciatoia la dashboard compare sullo schermo dove hai il mouse": {
        "en": "With the shortcut the dashboard appears on the screen where your mouse is",
        "fr": "Avec le raccourci, le tableau de bord apparaît sur l'écran où se trouve la souris",
        "es": "Con el atajo el panel aparece en la pantalla donde tienes el ratón",
        "zh": "使用快捷键时，仪表板会出现在鼠标所在的屏幕上"},

    # --- larghezza e finestra
    "Allarga la dashboard": {"en": "Widen the dashboard", "fr": "Élargir le tableau de bord",
                             "es": "Ensanchar el panel", "zh": "加宽仪表板"},
    "Torna alla larghezza normale": {"en": "Back to normal width", "fr": "Revenir à la largeur normale",
                                     "es": "Volver al ancho normal", "zh": "恢复正常宽度"},
    "A tutto schermo": {"en": "Full screen", "fr": "Plein écran", "es": "Pantalla completa", "zh": "全屏"},
    "Riaggancia al bordo dello schermo": {"en": "Dock back to the screen edge", "fr": "Rattacher au bord de l’écran",
                                          "es": "Volver a anclar al borde de la pantalla", "zh": "重新停靠到屏幕边缘"},

    # --- impostazioni a schede
    "Generale": {"en": "General", "fr": "Général", "es": "General", "zh": "常规"},
    "Titoli": {"en": "Instruments", "fr": "Instruments", "es": "Instrumentos", "zh": "品种"},
    "Mostra il pannello «{name}»": {"en": "Show the “{name}” panel", "fr": "Afficher le panneau « {name} »",
                                    "es": "Mostrar el panel «{name}»", "zh": "显示“{name}”面板"},
    "Le note si scrivono direttamente sulla bacheca: «+ Nota» per aggiungerne una, i pallini per cambiare colore.": {
        "en": "Notes are written right on the board: “+ Note” adds one, the dots change its colour.",
        "fr": "Les notes s’écrivent directement sur le tableau : « + Note » pour en ajouter, les pastilles pour la couleur.",
        "es": "Las notas se escriben directamente en el tablero: «+ Nota» para añadir una, los puntos para cambiar el color.",
        "zh": "便签直接写在面板上：“+ 便签”添加，圆点更改颜色。"},
    "La scheda «Questa settimana» mostra gli eventi del calendario da lunedì a domenica.": {
        "en": "The “This week” tab shows the calendar events from Monday to Sunday.",
        "fr": "L’onglet « Cette semaine » montre les événements du lundi au dimanche.",
        "es": "La pestaña «Esta semana» muestra los eventos del calendario de lunes a domingo.",
        "zh": "“本周”标签显示周一到周日的日历事件。"},
    "Con le impostazioni aperte le app sono in modalità configurazione: aggiungi programmi e link, tocca un'app per spostarla, rinominarla o toglierla.": {
        "en": "With the settings open the apps are in configuration mode: add programs and links, click an app to move, rename or remove it.",
        "fr": "Réglages ouverts, les apps sont en mode configuration : ajoutez programmes et liens, cliquez sur une app pour la déplacer, la renommer ou la retirer.",
        "es": "Con los ajustes abiertos las apps están en modo configuración: añade programas y enlaces, toca una app para moverla, renombrarla o quitarla.",
        "zh": "打开设置时应用处于配置模式：可添加程序和链接，点击应用可移动、重命名或删除。"},
}
# fmt: on
