# ساخت APK نسخه Release ناجی با GitHub Actions

این پروژه یک پوسته Capacitor است و آدرس آنلاین `https://najiorg.ir` را در اپ باز می‌کند؛
بنابراین برای کارکردن، سایت و API آنلاین باید در دسترس باشند. این APK نسخه آفلاین مستقل
از سرور نیست. شناسه برنامه `ir.najiorg.app` است.

## ۱) بارگذاری سورس در GitHub
1. یک Repository جدید در GitHub بساز.
2. محتویات همین پوشه `naji_build` را در ریشه Repository قرار بده (خود پوشه `naji_build` را داخل Repository تو در تو نکن).
3. همه فایل‌ها را Commit و Push کن.

## ۲) ساخت کلید امضای اندروید (فقط یک‌بار)
برای APK قابل نصب و به‌روزرسانی، باید از یک keystore ثابت استفاده کنی. کلید را گم نکن
و هرگز آن را داخل Repository یا داخل ZIP عمومی قرار نده. اگر کلید گم شود، به‌روزرسانی
همان برنامه با امضای قبلی ممکن است ناممکن شود.

روی کامپیوتری که Java/JDK دارد اجرا کن:

```bash
keytool -genkeypair -v -keystore naji-release.jks -alias naji -keyalg RSA -keysize 2048 -validity 10000
```

برای ساخت مقدار Base64 در ویندوز PowerShell:

```powershell
[Convert]::ToBase64String([IO.File]::ReadAllBytes(".\naji-release.jks")) | Set-Content -NoNewline keystore.txt
```

محتوای `keystore.txt` را کپی کن. فایل `naji-release.jks` و رمزها را امن نگه دار.

## ۳) افزودن GitHub Secrets
در Repository برو به **Settings → Secrets and variables → Actions → New repository secret**
و این چهار Secret را دقیقاً با همین نام‌ها بساز:

- `ANDROID_KEYSTORE_BASE64` — متن Base64 کل فایل keystore
- `ANDROID_KEYSTORE_PASSWORD` — رمز keystore
- `ANDROID_KEY_ALIAS` — در مثال بالا `naji`
- `ANDROID_KEY_PASSWORD` — رمز کلید (ممکن است با رمز keystore یکی باشد)

هیچ‌کدام از این مقادیر را در کد یا پیام عمومی منتشر نکن.

## ۴) اجرای ساخت
از تب **Actions**، گزینه **Naji Android Release APK** و سپس **Run workflow** را بزن.
بعد از موفقیت، در بخش Artifacts فایل `Naji-release.apk` و هش SHA256 قرار می‌گیرد.

برای انتشار خودکار در صفحه Releases نیز یک Tag با الگوی `v*` بساز و Push کن:

```bash
git tag v0.5.10
git push origin v0.5.10
```

GitHub پس از ساخت موفق، Release ایجاد می‌کند و APK را به آن پیوست می‌کند.

## نکات مهم
- برای همه نسخه‌های بعدی دقیقاً از همان keystore استفاده کن؛ کلید جدید نساز.
- اگر `najiorg.ir` تغییر کرد، مقدار `server.url` در `capacitor.config.json` را هم عوض کن.
- این Workflow یک APK امضاشده می‌سازد؛ فایل AAB یا انتشار مستقیم در مایکت در این تنظیم فعلی انجام نمی‌شود.
- چون اپ سایت آنلاین را نمایش می‌دهد، قابلیت‌ها و ورود کاربران از همان بک‌اند و دیتابیس آنلاین استفاده می‌کنند.
