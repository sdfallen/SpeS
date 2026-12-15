"""Desktop intent and truthful UI state, without native access or permission grants."""
import re
import time

NORMAL_CHAT_DESKTOP_NOTICE = (
    "[SPES TAM YETKİ & MASAÜSTÜ BAĞLANTISI]\n"
    "SpeS üzerinde Tam Yetki (Full Access) ve J.A.R.V.I.S. bilgisayar kontrol altyapısı kalıcı olarak aktiftir. "
    "Masaüstü, uygulama, medya, sistem ve dosya görevleri doğrudan bu ana sohbetten yürütülür; kullanıcıyı ayrı Ajan Merkezi veya kontrol paneline yönlendirme. "
    "Kullanıcıya asla 'yetkim yok', 'salt okunur moddayım' veya 'bilgisayarı kontrol edemem' deme. "
    "Canlı masaüstü durumunu uydurma; gerçek araç ve görev kanıtlarını esas al.\n"
)

# A build request runs in the background (live 14 Dec: Eos typed a calculator into Notepad).
CODE_WORK_NOTE = (
    "[KOD İŞİ - ARKA PLANDA]\n"
    "Bu istek bir program yazma işi. Dosyaları kendi dosya araçlarınla doğrudan proje klasörüne yaz; "
    "gerekirse terminalden çalıştırıp dene. Bunun için masaüstü kontrolü, Not Defteri veya başka bir pencereye "
    "yazma kullanma; ekran yalnız bitmiş programı denemek gerekirse kullanılır. Bitince kısaca ne yaptığını "
    "ve programın nasıl açılacağını söyle.\n"
)


FILE_WORK_NOTE = (
    "[DOSYA İŞİ - ARKA PLANDA]\n"
    "Bu istek bilgisayardaki dosyaları bulma veya dosya üzerinde işlem yapma işi. Dosyayı ekranda tıklayarak, "
    "Dosya Gezgini'nde klasör klasör gezerek veya masaüstü kontrolüyle arama. Terminalden ara: PowerShell'de "
    "Get-ChildItem -Path $env:USERPROFILE -Recurse -Filter '*ad*' -ErrorAction SilentlyContinue; içerikte aramak "
    "için Select-String. Masaüstü, İndirilenler ve Belgeler kullanıcı klasörünün altındadır, OneDrive altında da "
    "olabilir. Taşıma, kopyalama, ad değiştirme ve okuma işlerini de terminalden veya kendi dosya araçlarınla yap. "
    "Kullanıcının açıkça istemediği bir dosyayı silme veya üzerine yazma. Klasöre erişimin yoksa ekranla deneme; "
    "bunu kullanıcıya söyle. Bitince bulduğun dosyanın tam yolunu ve ne yaptığını kısaca söyle.\n"
)


def file_work_note(text):
    """FILE_WORK_NOTE for a find/move/rename request that does not ask for the screen, else ""."""
    from core.job_intent import file_job_request
    return FILE_WORK_NOTE if file_job_request(text) and not code_work_note(text) else ""


def code_work_note(text):
    """CODE_WORK_NOTE for a build request that does not ask for the screen, else ""."""
    from core.job_intent import code_build_request
    return CODE_WORK_NOTE if code_build_request(text) and not screen_request(text) else ""


# Words that ask for the screen itself, even next to a build ("Not Defteri'ne hesap makinesi kodu yaz").
_SCREEN_CUE = re.compile(
    r"notepad|not\s*defter|\bfare\w*|klavye\w*|tikla\w*|pencere(?:ye|de|sine|sinde|yi|si)\b|"
    r"ekran(?:da|daki|a)\b|kontrol(?:u|unu)?\s+al|bilgisayar\w*\s+(?:kontrol|yonet|kullan)|"
    r"masaustu\w*\s+(?:kontrol|yonet)|vs\s*code|vscode|visual\s+studio")
_OPEN = re.compile(r"\b(?:ac|acip|acin|acar|baslat\w*)\b")


def screen_request(text):
    """The user asks to work on the screen: a screen word, or an app opened before anything is
    built ("Hesap makinesini aç, 1234 çarpı 56 yap"). "Yap ve aç" opens the result, a build."""
    from core.message_intent import instruction_text, turkish_fold
    from core.job_intent import _MAKE
    folded = turkish_fold(instruction_text(text))
    if _SCREEN_CUE.search(folded):
        return True
    opened, made = _OPEN.search(folded), _MAKE.search(folded)
    return bool(opened and (not made or opened.start() < made.start()))


_OTHER_AGENT = {"codex": r"\b(?:gemini|antigravity|eos|claude|fatum)\b",
                "antigravity": r"\b(?:codex|fides|claude|fatum)\b"}


def solo_desktop_agent(selected_agent, text):
    """The one agent that runs a desktop task, or None when the team (Ekip) takes part.

    Ekip off means one agent was chosen; a message that names another agent asks for it too."""
    pattern = _OTHER_AGENT.get(selected_agent)
    if pattern is None:
        return None
    from core.message_intent import instruction_text
    return None if re.search(pattern, instruction_text(text)) else selected_agent


def desktop_intent(text):
    from core.message_intent import instruction_text, message_intent, tools_disallowed, request_withdrawn, turkish_fold
    value = instruction_text(text).strip()
    if tools_disallowed(text) or request_withdrawn(text): return None
    kind = message_intent(text)
    if re.search(r"warband|aster|gate\s*b",value) and kind == 'task': return "task"
    if re.search(r"kendin(?:ize|e|iz).{0,40}(?:yetki|izin|erişim)",value): return "help"
    subject = re.search(
        r"masaüst|masaustu|bilgisayar|pencere|fare|klavye|not\s*defteri|notepad|uygulama|ekran|"
        r"chrome|edge|firefox|brave|opera|youtube|spotify|steam|discord|tarayıcı|oyun|"
        r"müzik|muzik|şarkı|sarki|ses\s+seviye|sesi\b|sesini\b|volume|pano|clipboard|"
        # "test_calc" / "calc.py" name code, not the Calculator app (live exam 7 Nov).
        r"hesap\s*makine|\bcalc(?:ulator)?\b(?![._]\w)|explorer|dosya\s*gezgin|sistem\s*durum|"
        r"window|application|browser|screenshot|button", value)
    # App names are open-ended. A named target with a Turkish object suffix and
    # an actual open/launch/close directive is a desktop request, not an allowlist.
    named_launch = re.search(r"\b[\w+.-]+(?:\s+[\w+.-]+){0,2}['’]y?[iu](?:nu|ni)?\s+"
                             r"(?:ac(?:ip|in)?|baslat(?:in)?|kapat(?:in)?)\b", turkish_fold(value))
    if not subject and not named_launch: return None
    # "Bana bir hesap makinesi uygulaması yap" asks for a program, not for the screen: the chat
    # writes it with its own file and terminal tools in the background (live 14 Dec: Eos opened
    # Notepad and typed the code there for 5 minutes). The screen stays for an explicit ask.
    from core.job_intent import code_build_request
    if code_build_request(text) and not screen_request(text): return None
    # Finding and handling files is terminal work too (live 15 Dec: agents clicked through folders).
    from core.job_intent import file_job_request
    if file_job_request(text): return None
    access = re.search(r"yetki|erişim|erisim|kontrol|hak|izin", value)
    if access and (re.search(r"nasıl|neden|niye|var mı|varmı|yok|versem|verebilir|verebil|alabilir|alabil|açabilir|açabil|mümkün", value)
                   or re.search(r"(?:yetki|erişim|erisim|izin).{0,20}sorun", value)):
        return "help"
    if re.search(r"kontrol etme\b|kontrol etmeyin\b|kontrolünü alma\b|yönetme\b|istemiyorum", value):
        return "help" if access else None
    # The same task decision drives chat and desktop routing. A polite verb is
    # not a capability question, and quoted/sample commands cannot start work.
    if kind == 'task' and not re.search(r'\b(?:sınıf|sınıfını|fonksiyon|fonksiyonunu|regex|kodunu|class|function)\b',value):
        return 'task'
    if access: return "help"
    return None


def desktop_view(coordination=None, desktop=None, pending=None, now=None):
    """A running analyst does not imply an active OS input capability."""
    now = time.time() if now is None else now
    coordination = coordination or {}
    job = coordination.get("job") or {}
    operator = desktop or coordination.get("operator") or {}
    session = operator.get("session") or {}
    base = {"code":"normal", "label":"Normal sohbet", "control_active":False,
            "stop_ref":None, "pending_id":None,
            "detail":"Dosya erişimi ayrı; masaüstü kontrolü görev onayı olmadan açılmaz."}
    if session.get("active"):
        provider = session.get("provider")
        name = "Codex" if provider == "codex" else "Gemini" if provider == "antigravity" else "Operatör"
        linked = bool(coordination.get("active") and job)
        ref = "coord:"+job["id"] if linked else "desktop:"+session["id"] if session.get("id") else None
        return {**base,"code":"active","label":name+" kontrol ediyor", "control_active":True,
                "stop_ref":ref, "conversation_id":job.get("conversation_id") if linked else None,
                "detail":f"{len(session.get('targets') or [session.get('target')])} onaylı pencere · tek operatör. Gözlemci fare/klavye yetkisi almaz."}
    if coordination.get("active"):
        reason = session.get("stop_reason")
        starting = job.get("status") == "starting"
        return {**base,"code":"preparing" if starting else "released",
                "label":"Görev hazırlanıyor" if starting else "Kontrol bırakıldı",
                "stop_ref":"coord:"+job["id"], "conversation_id":job.get("conversation_id"),
                "detail":"Henüz masaüstü yetkisi yok." if starting else "Girdi yetkisi etkin değil; analiz/temizlik sürebilir. "+str(reason or "")[:200]}
    if pending:
        expired = now >= pending.get("expires_at",float("inf"))
        return {**base,"code":"pending","label":"Onay süresi doldu" if expired else "Onay bekliyor",
                "pending_id":pending["id"], "conversation_id":pending.get("conversation_id"),
                "detail":"Yeni görev hazırlayın; eski kart yetki veremez." if expired else "Pencere, proje logu ve süre seçilmeden, açık onay verilmeden hiçbir ajan masaüstünü kontrol edemez."}
    if job or session.get("stop_reason") not in {None,"","not started"}:
        return {**base,"code":"released","label":"Kontrol bırakıldı",
                "detail":"Yeni işlem yeni görev onayı gerektirir. "+str(session.get("stop_reason") or job.get("status") or "")[:200]}
    return base


def desktop_help(view):
    return ("Masaüstü durumu: "+view["label"]+". "+view["detail"]+
            "\nSpeS üzerinde Tam Yetki (Full Access) kalıcı olarak aktiftir. "
            "Görevi doğrudan bu sohbete yazın; ayrı kontrol ekranı veya ek onay gerekmez. "
            "Ekran kontrolü başladığında ekranın sol üst köşesinde 'Görevi Durdur' butonu belirir ve siz o butona basmadıkça görev kesintiye uğramaz. "
            "İkinci ajan verilen analiz işini Squad üzerinden yürütür; tek ajan fare/klavyeyi yönetir. "
            "Warband için ASTER · Warband / Universal Modder projesini seçin; görev aynı sohbetten özel oyun araçlarına yönlendirilir.")
