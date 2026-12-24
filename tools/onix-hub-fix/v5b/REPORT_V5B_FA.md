# بازتولید مقیاس واقعی Onix Hub — v5b

## نتیجه

رد شدن هر دو نسخه در مقیاس واقعی بازتولید شد و علتش با تفکیک چک‌ها ثابت شد:
چک هم‌ترازی serializer در `0x6fe83` — entryهای با اندیس مضرب ۱۶ باید RUN باشند.
RUN اجباری v3/v4 بعد از شکاف، اندیس entryها را جابه‌جا می‌کند و lookahead
هم‌ترازی serializer (`0x6fd40`) آن را ندیده است؛ گاهی با RUN هم‌ترازی اضافه
جبران می‌شود و گاهی entry مضرب ۱۶ نرمال می‌افتد و generate صفر برمی‌گرداند
(`NAPS generator rejected the model`).

## مدل مصنوعی

سه مدل، هر سه: شکاف continuation با ۵۵ span، appended ‏۵۰۴ span در انتها،
metadata tail ‏۹۵ span، re-encoded ‏۷۷، طول‌های نامنظم و ناهم‌تراز
(میانگین طول ≈ `0x21618` تا total logical مدل‌های B/C ≈ ‏42761×256KiB لاگ)،
bounds شبیه فایل (nbounds≈45k، لاگ: 46401 فایل).

- RUN طبیعی از `gap_before`: فیلد force در plan span ‏(`+0x28`) از روی
  `0x878e0` خوانده شد — span بعد از RUN پایه force=1 می‌گیرد؛ الگوی force
  از یک پاس serializer روی discontinuityها ساخته شد (تراکم ≈۱/۱۵، مثل blob
  واقعی)، نه RUN برای همهٔ spanها مثل هارنس قبلی. discontinuity فشرده از
  re-encoded/appended/metadata می‌آید؛ در مدل C هر re-encoded دو
  discontinuity دارد (رفت به ناحیهٔ appended و برگشت)، جمعاً ۱۵۶.
- A: ‏42761 plan span. B: ‏81988 plan span (مخرج خطای لاگ؛ present ‏81933).
  C: ‏81988 span با پارامترهای sweep ‏(seed 26، gap_start=20000، disc-pairs)
  که v4 در آن رد می‌شود.

## اجرا روی اصل/v3/v4 ‏(`RESULTS.log`، زنجیرهٔ واقعی generate→parse→graph)

| مدل | اصل | v3 | v4 |
|---|---|---|---|
| A ‏42761 | graph: `used 42706 of 42761` | OK، graph سالم | OK، graph سالم |
| B ‏81988 | graph: `used 81933 of 81988` — عین لاگ | **generator rejected** | OK، graph سالم |
| C ‏81988 | graph: `used 81933 of 81988` — عین لاگ | OK، graph سالم | **generator rejected** |

در مدل‌های قبول‌شده graph هر 81933 span حاضر را با logical/comp/len درست
برگرداند (mismatches=0) و terminal-likeها ۵۶ تا بودند (۵۵ شکاف + terminal).

## تفکیک چک‌ها (NOP تکی هر مسیر رد serializer)

| چک | آدرس | v3 روی B | v4 روی C |
|---|---|---|---|
| entry[16k] باید RUN باشد | `0x6fe83` | **نجات: generate OK** | **نجات: generate OK** |
| RUN مجاور | `0x6fec4` | هنوز رد | هنوز رد |
| دلتای پنجرهٔ `0x40000` ‏(≥0x100) | `0x704b7` | هنوز رد | هنوز رد |
| ظرفیت blob | `0x6ff64` | هنوز رد | هنوز رد |
| `plan_ac>15`/اشاره‌گر null | `0x6fefa`/`0x6ff0a` | هنوز رد | هنوز رد |

با NOP فقط چک هم‌ترازی، blob ساخته شد و نقص دیده شد: v3 روی B ‏bad16=7
(اولین: entry ‏35024، بلافاصله بعد از شکاف) و v4 روی C ‏bad16=1
(entry ‏21424)؛ adjRUN=0 و graph در هر دو سالم و بدون mismatch. پس تنها
مانع، همان چک است و بقیهٔ blob درست است.

## نرخ و مرز اثبات

- شبیه‌ساز آینهٔ serializer ‏(`sim.c`، خروجی‌اش با هارنس واقعی entryبه‌entry
  یکی بود) در sweep ‏(`SWEEP.log`): v3 در حدود ۴۰٪ پارامترهای واقع‌گرایانه
  bad16 می‌دهد؛ v4 به‌ندرت (disc-pairs: ‏1/1640؛ جابه‌جایی ریز gap_start:
  ‏1/6153؛ چندشکافی: 0/400). یعنی v4 بیشتر وقت‌ها با RUN هم‌ترازی اضافه
  جبران می‌شود (در مدل B ‏۱۶ RUN اضافه) ولی تضمینی نیست.
- مدل C از sweep انتخاب شده؛ جای واقعی شکاف و الگوی دقیق force/discontinuity
  مدل ماهان در فایل‌ها نیست، پس ادعا نمی‌شود پارامتر واقعی همان seed 26 است.
  ثابت‌شده: در مقیاس واقعی هر دو نسخه با همین مکانیزم رد می‌شوند و علت
  رد در مدل‌های بازتولیدشده فقط چک `0x6fe83` است. برای v4 واقعی، با حذف
  بقیهٔ چک‌ها از روی کد (اصل با همان مدل قبول شده بود و v4 فقط entry
  اضافه و یک logical در جدول پنجره را عوض می‌کند)، محتمل‌ترین و تنها
  مسیر رد سازگار با سند همین چک است؛ اثبات قطعی‌اش نیازمند مدل واقعی است.
- نکتهٔ جانبی سنددار: غار v3/v4 برای هر span جدول bounds را خطی می‌گردد؛
  با nbounds≈45k در هارنس ۲٫۱ ثانیه طول کشید در برابر ۰٫۰۴۵ ثانیهٔ اصل.

## فایل‌ها

- `gen_model.py` مدل‌های A/B، `gen_v4reject.py` + `sim_dump.c` مدل C
- `harness.c`/`harness_main.c`/`build.sh` هارنس (loader از `naps_native_v3.c`)
- `sim.py`/`sim.c` شبیه‌ساز serializer و sweep
- `run_all.sh` اجرای کامل، `RESULTS.log` و `SWEEP.log` خروجی‌ها
- مدل‌ها: `model_a_42761.bin`، `model_b_81988.bin`، `model_c_v4reject.bin`
  (+ `.json` پارامترها)
