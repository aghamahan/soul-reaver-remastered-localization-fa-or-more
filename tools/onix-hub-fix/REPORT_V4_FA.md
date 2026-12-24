# اصلاح دور چهارم Onix Hub v18 — NAPS generator rejected

لاگ ماهان: اجرای 03:05 UTC با v3، خطای `NAPS generator rejected the model`.
رشته فقط از generate@0x87d50 صفر می‌آید (ارجاع 0x8ba78 و 0x9d196).

## ریشه
v3 بعد از هر span شکاف، gap_before span بعدی را 1 می‌کرد؛ RUN اجباری
lookahead هم‌ترازی serializer (0x6fd40) را دور می‌زد. چک 0x6fe83:
entryهای 0،16،32… باید RUN باشند. در رشته شکاف بلند، مضرب 16 روی
entry نرمال می‌افتد و serializer صفر برمی‌گرداند. تفکیک علت آفلاین:
NOP فقط همین چک، ردها را حذف کرد؛ چک مجاورت/دلتا/ظرفیت نه.

## اصلاح v4
RUN اجباری فقط وقتی span بعدی داخل قطعه 0x40 نیست (آخرین span شکاف).
کد تازه در غارهای int3: 0x172804، 0x174467، 0x1603ca، 0x15e64f،
0x15fa6f، 0x174e84، 0x174e90؛ اسکریپت make_v4_patch.py.

## تست آفلاین
هارنس naps_native_v3 روی v4: همه کیس‌های v3 همان نتیجه (offline_test_v4.log).
مقیاس 5000 span با شکاف هر 2/7/16/100: generate و graph سالم.
شکاف 55تایی با pre=1..31: generate و graph سالم (145 span حاضر).

## خروجی
- ~/workspace/your_files/onix-hub-v18-naps-fix-v4/onix-hub.elf
  SHA256 38a7558ef7be99304f40b3b00a99dcff0232066817ef10b3974d6e1e5f1de668
- zip SHA256 699803b5c0d3dde67af5eae82d61e9e3f38810b66c9b03d823f2962cea529927

ثابت‌نشده: مدل واقعی ماهان در فایل‌ها نیست؛ قبولی فقط با تست کنسول اوست.
