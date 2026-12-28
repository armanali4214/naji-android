# ناجی — نسخه تازه با ذخیره‌سازی دائمی و قابلیت‌های پروفایل/چت

## اجرا

Python 3.12 پیشنهاد می‌شود.

```bash
pip install -r requirements.txt
uvicorn backend.main:app --host 0.0.0.0 --port 3000
```

## تنظیم Runflare

برای سرویس `naji-main` یک Persistent Disk بسازید و Mount Path را دقیقاً `/data` قرار دهید. برنامه دیتابیس و فایل‌های بارگذاری‌شده را در این مسیر نگه می‌دارد:

- دیتابیس SQLite: `/data/naji.db`
- عکس پروفایل، عکس گروه و رسانه‌ها: `/data/uploads/`
- کلید امضای نشست ادمین: `/data/.secret_key`

برای شروع کاملاً تازه، دیسک متصل‌شده باید خالی باشد. این بسته دیتابیس کاربران قدیمی را همراه ندارد و دیتابیس را در اولین اجرا می‌سازد. پاک‌کردن یا فرمت‌کردن دیسک موجود، اطلاعات آن را برای همیشه حذف می‌کند؛ پیش از آن مطمئن شوید دیسک درست را انتخاب کرده‌اید.

## تنظیمات محیطی

- `NAJI_LAUNCH_PASSWORD`: رمز افتتاح اولیه (پیش‌فرض فعلی در سورس)
- `NAJI_MASTER_ADMIN_PASSWORD`: رمز ادمین اصلی
- `NAJI_SECRET_KEY`: در صورت تعیین، جایگزین کلید پایدار ساخته‌شده در `/data/.secret_key` می‌شود.

## تغییرات این نسخه

- ذخیره دیتابیس، رسانه‌ها و کلید امضای مدیریت در `/data`.
- نمایش تصویر فرستنده کنار هر پیام و امکان بازکردن بیو با کلیک؛ بیو شامل نام، شناسه، رتبه و دکمه پیوی است.
- پاسخ به پیام با نگه‌داشتن آن به مدت پنج ثانیه؛ پیام پاسخ به شناسه پیام اصلی در دیتابیس متصل می‌شود.
- جدول مالکیت دائمی تم‌های خریداری‌شده؛ خرید دوباره لازم نیست و فعال‌سازی مجدد تم متعلق به کاربر رایگان است.
- ورود مدیریت با توکن فقط در حافظه همان صفحه؛ با خروج/بارگذاری مجدد، رمز مدیریت دوباره لازم است. تا پیش از ورود، APIهای مدیریتی توکن معتبر می‌خواهند.
- نمایش نشان Admin پس از فعال‌سازی نشست مدیریت.
- بررسی مسیر و نوع فایل‌های آپلودی و ذخیره رسانه‌ها در پوشه دائمی.

## نکته امنیتی

رمزهای پیش‌فرض موجود در سورس را پیش از استفاده عمومی با متغیرهای محیطی امن و قوی جایگزین کنید. رمزهای مدیریتی را در پیام عمومی یا مخزن کد منتشر نکنید.


## اصلاح نمایش تصاویر و پوسته اندروید
- آپلودهای جدید از مسیر `/api/media/<filename>` ارائه می‌شوند.
- مسیر قدیمی `/uploads/<filename>` برای سازگاری با فایل‌های قبلی حفظ شده است.
- فرانت‌اند مسیرهای نسبی رسانه را به URL هم‌مبدأ تبدیل می‌کند.
- فایل `capacitor.config.json` و `package.json` برای آماده‌سازی پوسته APK افزوده شده‌اند؛ مراحل ساخت در `ANDROID_BUILD_FA.md` است.


## نسخه 0.5.0 — اصلاح پیوی و مدیریت گروه
- عنوان و تصویر هر گفتگوی خصوصی برای هر عضو بر اساس طرف مقابل نمایش داده می‌شود.
- حذف گفتگو از فهرست شخصی و بلاک‌کردن کاربر در پیوی اضافه شد.
- انتخاب پیام با یک کلیک، نوار پاسخ را فعال می‌کند.
- مدیریت گروه: تغییر نام و تصویر، خروج اعضا، و انتقال مالکیت با بررسی شناسه و نمایش پروفایل مقصد.
- انتقال مالکیت از گفتگوی «مدیریت گروه» انجام می‌شود و مقصد باید آن را تأیید کند؛ پس از تأیید، مالکیت در دیتابیس تغییر می‌کند و پیام نتیجه برای هر دو طرف در همان گفتگو ثبت می‌شود.
- جدول‌های جدید برای بلاک، مخفی‌سازی گفتگو و درخواست انتقال مالکیت هنگام راه‌اندازی به‌صورت خودکار ساخته می‌شوند.


## ورود مدیر اصلی از هر دستگاه
برای فعال‌شدن ورود به حساب مدیر اصلی با رمز مدیریت، متغیر محیطی `NAJI_MASTER_ADMIN_PASSWORD` را در تنظیمات سرویس Runflare قرار دهید. رمز را داخل فایل‌های فرانت‌اند یا مخزن عمومی قرار ندهید. پس از ورود موفق، همان مرورگر برای ۱۲ ساعت با یک نشست امضاشده وارد حساب `3410845450` می‌شود؛ توکن دائمی دستگاه اصلی تغییر نمی‌کند.


## Store payment status (temporary)
- Regular users: creating a store order is disabled and returns `درگاه پرداخت پیدا نشد.` until Myket billing is configured.
- Active administrators: store packages are granted immediately without an external payment gateway.
- The administrator orders panel is read-only. Manual approve/reject actions are removed.
- Myket billing is not integrated or enabled in this build.

## Naji v0.5.8 — Messaging update

This update preserves the existing SQLite schema and adds safe `CREATE TABLE IF NOT EXISTS` migrations for message reactions, pinned messages, online presence, and read receipts.

Added:
- Message reactions (👍 ❤️ 😂 😮 😢 🔥), one reaction per user per message.
- Voice recording in supported browsers, using the existing authenticated media upload route and audio message type.
- Editing own text messages and deleting own messages.
- Group/global message pinning by the group owner or an authenticated admin.
- Last-seen/online presence for the other participant in a private chat.
- Browser notifications for incoming messages while the page is hidden (requires notification permission); opening a chat records read receipts.

The earlier admin order cleanup and active-ban list/unban tools are retained.

Before deployment, back up `/data/naji.db` and `/data/uploads`. Run the app with the same persistent `/data` mount as the previous version. Browser voice recording and notifications require HTTPS (localhost is also accepted by modern browsers).

## Naji 0.5.9 — Message reporting
- Added a report action beside message actions for messages sent by other users.
- Report submissions require a reason (5–1000 characters) and are limited to one report per reporter per message.
- Added an admin reports queue with reporter details, reported user details, message snapshot, reason, navigation to the chat, report resolution, and a direct ban action.
- Added persistent `message_reports` storage and a safe `user_bans.banned_by` migration.
- Updated user bans to preserve account name, avatar, balance, messages, and group memberships; only access is restricted until the ban expires.


## ساخت APK امضاشده با GitHub
راهنمای کامل: `GITHUB_ANDROID_RELEASE.md`. فایل Workflow در `.github/workflows/android-release.yml` است.
