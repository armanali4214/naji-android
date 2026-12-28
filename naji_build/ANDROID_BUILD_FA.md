# ساخت اپ اندروید ناجی

این پروژه از رابط آنلاین `https://najiorg.ir` استفاده می‌کند و حساب‌ها و گفتگوها روی همان سرور می‌مانند.

## پیش‌نیاز
- Node.js نسخه LTS
- Android Studio و Android SDK
- اتصال اینترنت برای دریافت وابستگی‌های Capacitor و Gradle

## ساخت پروژه اندروید
در پوشه اصلی پروژه اجرا کنید:

```bash
npm install
npx cap add android
npx cap sync android
npx cap open android
```

در Android Studio از منوی Build گزینه Build APK(s) را انتخاب کنید.

## نکته
این پوسته اپ، سایت آنلاین را در اپ باز می‌کند؛ برای دریافت اعلان‌های پس‌زمینه باید بعداً Push Notification واقعی و سرویس ارسال اعلان به سرور اضافه شود. WebSocket هنگام باز بودن اپ فعال است.
