# DeepScope — مكتشف النطاقات وقياس TLS/SNI

**الإصدار:** 1.0.0  
**المنصة:** Android (Python + Kivy)  
**الحد الأدنى:** Android 7.0 / API 24  
**هدف البناء:** Android API 36

## ماذا يفعل التطبيق؟

1. يجمع أسماء المضيفات من سجلات الشهادات العامة Certificate Transparency عبر `crt.sh` عند تفعيل الخيار.
2. يضيف قائمة محلية من أسماء الخدمات والبيئات الشائعة، مع دعم عمق 1 أو 2 أو 3.
3. يقبل مضيفات إضافية يكتبها المستخدم، بشرط أن تكون داخل النطاق الجذري المدخل.
4. يتحقق من DNS ثم يختبر اتصال TCP/443 وTLS باستخدام SNI وعمليات تحقق الشهادة الافتراضية (مع حزمة CA من certifi عند توفرها).
5. يعرض درجة **جاهزية HTTPS/TLS التقنية** من 100، ويصدر النتائج إلى CSV.

## معنى الدرجة

الدرجة ليست احتمال نجاح VPN. إنها مؤشر فني محدود مبني على: حل DNS، الوصول إلى TCP/443، نجاح تفاوض TLS مع شهادة موثوقة ومطابقة للمضيف، إصدار TLS، والاستجابة إلى طلب HTTP HEAD بسيط.

حتى الدرجة 100 لا تثبت أن المضيف سيعمل كـSNI داخل تطبيق VPN؛ لأن ذلك يعتمد على إعدادات النفق، وسياسة الخادم، ومزود الإنترنت، وطريقة المصادقة. لا يتصل التطبيق بخوادم بروكسي ولا ينشئ نفق VPN ولا يفحص منافذ أخرى.

## الاستخدام المصرّح فقط

استخدم التطبيق على نطاق تملكه أو لديك تصريح صريح بفحصه. يجب تفعيل مربع تأكيد التصريح قبل بدء الفحص. كل الأسماء الإضافية تُرفض ما لم تكن ضمن النطاق نفسه، ولا توجد عملية مسح لعناوين IP أو نطاقات عامة.

## التشغيل على الكمبيوتر للاختبار

يتطلب Python 3.10 أو أحدث لتجربة نسخة الكمبيوتر. من مجلد المشروع:

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements-desktop.txt
python main.py
```

أو شغّل `run_desktop.ps1` لتجهيز البيئة الافتراضية وتثبيت المتطلبات وتشغيل الواجهة تلقائياً.

Linux / macOS:

```bash
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements-desktop.txt
python main.py
```

## بناء APK على Windows 10 باستخدام WSL2

Buildozer لا يبني Android APK مباشرة من Windows؛ استخدم WSL2 مع Ubuntu 26.04 أو Linux/macOS. إعداد API 36 في هذا المشروع يستخدم Python 3.14 و`python-for-android` فرع `develop` وNDK 29 وفق تعليمات Buildozer الحالية.

1. افتح PowerShell كمسؤول وثبّت WSL2 مع Ubuntu 26.04:

```powershell
wsl --install -d Ubuntu-26.04
```

أعد تشغيل Windows عند الطلب، ثم افتح Ubuntu وأنشئ اسم مستخدم Linux.

2. فك ضغط المشروع على Windows في مجلد مثل `C:\DeepScope`.

3. افتح PowerShell عادياً داخل مجلد المشروع وشغّل:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\build_android_wsl.ps1
```

ينسخ السكربت المشروع إلى نظام ملفات Linux داخل WSL (وهو المسار الموصى به من Buildozer)، يشغّل البناء، ثم يعيد APK إلى مجلد `bin` داخل مجلد المشروع على Windows.

يمكن أيضاً تنفيذ `build_android.sh` مباشرة من Ubuntu بعد نسخ المشروع إلى مجلد Linux مثل `~/DeepScope`، مع تثبيت متطلبات Ubuntu 26.04 وRust كما هو موضح في https://buildozer.readthedocs.io/en/stable/installation/.

## التثبيت على الهاتف

انسخ ملف APK الناتج من `bin/` إلى الهاتف وثبّته، أو استخدم ADB من WSL بعد تفعيل USB debugging. لا يتضمن هذا الأرشيف APK جاهزاً؛ يتضمن المشروع المصدري وسكربت البناء لأن إعداد Android SDK/NDK يتم على جهاز البناء.

## النشر على GitHub وبناء APK تلقائياً

يتضمن المشروع سير عمل GitHub Actions في `.github/workflows/android.yml`. بعد رفع المشروع إلى الفرع `main` سيبدأ بناء APK تلقائياً، كما يمكن تشغيله يدوياً من تبويب Actions عبر `Build DeepScope Android APK`. بعد نجاحه نزّل الملف من قسم Artifacts باسم `DeepScope-Android-debug-APK`. هذا APK تجريبي (debug)، وليس إصداراً موقّعاً للنشر في Google Play.

### النشر من Windows 10

1. ثبّت [Git for Windows](https://git-scm.com/download/win) و[GitHub CLI](https://cli.github.com/).
2. افتح PowerShell داخل مجلد المشروع ونفّذ `gh auth login` ثم أكمل تسجيل الدخول في المتصفح.
3. نفّذ الأمر التالي لإنشاء مستودع خاص باسم `DeepScope-Android` ورفع المشروع:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\publish_github.ps1
```

يمكن تغيير الاسم أو جعل المستودع عاماً صراحةً، لكن الوضع الافتراضي خاص:

```powershell
.\publish_github.ps1 -RepositoryName "DeepScope-Android" -Visibility private
```

لا يطلب السكربت منك نسخ رمز وصول أو كلمة مرور إلى المحادثة؛ يستخدم جلسة GitHub CLI المسجلة على جهازك.

## الملفات

- `main.py` — الواجهة العربية وتفاعل التطبيق.
- `scanner.py` — اكتشاف الأسماء وفحص DNS/TLS/SNI وتصدير CSV.
- `data/subdomain_words.txt` — قائمة أسماء محلية قابلة للتعديل.
- `assets/` — الشعار والأيقونة وشاشة البداية.
- `buildozer.spec` — إعدادات إنشاء APK.
- `build_android.sh` — سكربت بناء Linux/WSL.
- `build_android_wsl.ps1` — مشغل PowerShell لـWSL.
- `tests/` — اختبارات الإدخال وحدود النطاق.

## استكشاف الأخطاء

- فشل `crt.sh` لا يوقف الفحص؛ سيكمل التطبيق بقائمة الأسماء المحلية والمدخلات الإضافية.
- عدم ظهور مضيف لا يثبت أنه غير موجود؛ قد لا يكون له سجل شهادة منشور أو قد لا يكون ضمن قائمة الكلمات.
- فشل TLS قد ينتج من شهادة غير موثوقة أو اسم لا يطابق الشهادة أو سياسة TLS أو انقطاع الشبكة.
- لا تشارك نتائج المضيفات أو عناوين IP دون إذن مالك النطاق.
