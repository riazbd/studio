# একবারের সেটআপ (মালিকের জন্য)

এই ধাপগুলো শুধু একবারই করতে হবে। এরপর প্রতি সপ্তাহে একটা ১০-১৪ মিনিটের হাতে-আঁকা ধাঁচের ফিল্ম (শনিবার) আর সেই ফিল্ম থেকে কাটা দুটো Short (রবিবার ও বুধবার) নিজে থেকে তৈরি আর আপলোড হবে। YouTube API অডিট পাস না হওয়া পর্যন্ত আপলোড বন্ধ থাকে, ভিডিও তৈরি হয়ে জমা থাকে।
Modal আর Cloudflare-এর সেটআপ আগেই হয়ে গেছে।

সব কী (key) আর টোকেন `story-factory/.env` ফাইলে বসবে। ফাইলটা কোথাও শেয়ার বা আপলোড হয় না।

```
CF_ACCOUNT_ID=...
CF_API_TOKEN=...
MODAL_TOKEN_ID=ak-...
MODAL_TOKEN_SECRET=as-...
GEMINI_API_KEY=...        # ধাপ ২
YOUTUBE_API_KEY=...       # ধাপ ৩
TELEGRAM_TOKEN=...        # ধাপ ৮
SF_AUDITED=0              # অডিট পাস হলে 1 করে দিতে হবে (ধাপ ৭)
```

## ১. Google Cloud প্রজেক্ট (২ মিনিট)
1. <https://console.cloud.google.com/projectcreate> খোলো, আর যে Google অ্যাকাউন্টে চ্যানেল থাকবে সেটা দিয়ে ঢোকো।
2. নাম দাও `story-factory`, তারপর **Create**।

## ২. Gemini API key (ফ্রি)
1. <https://aistudio.google.com/apikey> খোলো, তারপর **Create API key**।
2. প্রজেক্ট হিসেবে `story-factory` বেছে নাও।
3. key-টা কপি করে `.env`-এ `GEMINI_API_KEY=` এর পরে বসাও।

এই key দিয়ে গল্প, স্ক্রিপ্ট আর ছবির মান যাচাই হবে। এটা ছাড়াও সিস্টেম চলে, কিন্তু তখন Cloudflare-এর ছোট ফ্রি সীমা খরচ হয়ে যায়।

## ৩. YouTube Data API চালু করা
1. <https://console.cloud.google.com/apis/library/youtube.googleapis.com> খোলো (প্রজেক্ট `story-factory`), তারপর **Enable**।
2. **APIs & Services → Credentials → Create credentials → API key** চাপো।
3. key-টা কপি করে `.env`-এ `YOUTUBE_API_KEY=` এর পরে বসাও। এটা দিয়ে কোন গল্পের ভিডিও এখন জনপ্রিয় তা খোঁজা হয়।

## ৪. OAuth (আপলোডের অনুমতি)
1. **APIs & Services → OAuth consent screen** খোলো। User type: **External**। App name: `Story Factory`। দুই জায়গায় নিজের ইমেইল দাও।
2. **Audience / Test users**-এ নিজের Gmail যোগ করো।
3. **Publishing status: In production** চাপো (Publish app)। এটা জরুরি। "Testing" অবস্থায় থাকলে আপলোডের অনুমতি ৭ দিন পর বাতিল হয়ে যায়।
   Google যাচাই (verification) না হলেও চলবে। সাইন-ইনের সময় শুধু একটা "unverified app" সতর্কবার্তা দেখাবে।
4. **Credentials → Create credentials → OAuth client ID** চাপো। Application type: **Desktop app**।
5. JSON ফাইলটা ডাউনলোড করো, নাম বদলে `client_secret.json` রাখো, আর `story-factory/` ফোল্ডারে রাখো।

## ৫. নতুন YouTube চ্যানেল (Brand channel)
1. <https://www.youtube.com/channel_switcher> খোলো, তারপর **Create a channel**।
2. নামের প্রস্তাব (পছন্দ না হলে নিজের নাম দাও):
   - **Lantern Tales** (প্রথম পছন্দ)
   - Painted Tales
   - Quiet Watercolor Stories
3. লোগো আর ব্যানার চাইলে আমি একই আঁকার স্টাইলে বানিয়ে দেবো।

## ৬. একবার সাইন-ইন (নিজের কম্পিউটারে)
`story-factory` ফোল্ডারে এই কমান্ড চালাও:

```
python -m sf auth client_secret.json
```

ব্রাউজার খুলবে। সেখানে Google অ্যাকাউন্ট বাছো, তারপর **নতুন চ্যানেলটা** (ধাপ ৫) বাছো, তারপর Allow চাপো।
"unverified app" দেখালে **Advanced → Go to Story Factory** চাপো।
এতে `data/token.json` তৈরি হবে, আর ডিপ্লয়ের সময় সেটা সার্ভারে চলে যাবে।

## ৭. YouTube API অডিট (পাবলিক আপলোডের জন্য)
নতুন API প্রজেক্ট থেকে আপলোড করা ভিডিও Google প্রথমে private রাখে, অডিট পাস না হওয়া পর্যন্ত।

1. <https://support.google.com/youtube/contact/yt_api_form> খোলো, তারপর "YouTube API Services - Audit and Quota Extension Form" পূরণ করো।
2. উত্তর দেওয়ার জন্য কিছু কথা:
   - নিজের চ্যানেলে নিজের তৈরি অ্যানিমেটেড গল্পের ভিডিও আপলোড করা হয়।
   - একটাই ব্যবহারকারী (তুমি নিজে)।
   - দিনে ১-২টা আপলোড হয়।
   - অন্য কারও ডেটা নেওয়া হয় না।
3. অডিট পাস হলে `.env`-এ `SF_AUDITED=1` দাও (অথবা আমাকে বলো)। তখন থেকে ভিডিও নিজে থেকেই পাবলিক হবে।
4. তার আগ পর্যন্ত প্রতিটা ভিডিও private আপলোড হবে। Telegram-এ Studio লিংক আসবে, সেখান থেকে এক ক্লিকে পাবলিক করা যাবে।

## ৮. Telegram বট
1. Telegram-এ **@BotFather** খোলো, তারপর `/newbot` পাঠাও।
2. বটের একটা নাম দাও। BotFather একটা টোকেন দেবে। সেটা `.env`-এ `TELEGRAM_TOKEN=` এর পরে বসাও।
3. নিজের বটকে `/start` পাঠাও। chat id সিস্টেম নিজেই খুঁজে নেবে।

প্রতিটা আপলোড, প্রতিদিনের সারাংশ (কতটা ফ্রি ক্রেডিট বাকি) আর কোনো সমস্যা হলে, সব Telegram-এ আসবে।

## ৯. চালু করা
ওপরের কী আর ফাইলগুলো আমাকে দাও, অথবা নিজে `.env`-এ বসাও। তারপর:

```
modal deploy sf/modal_app.py
VPS_HOST=<VPS-এর IP> VPS_PASS=... python deploy/deploy.py
```

সার্ভারে `story` নামে আলাদা ইউজারের অধীনে `/opt/story-factory` ফোল্ডারে দুটো সার্ভিস চলবে: `story-producer` আর `story-tick`।
এগুলো কম অগ্রাধিকারে চলে (`Nice=19`, CPU সর্বোচ্চ ১টা কোর, RAM সর্বোচ্চ 2 GB), তাই সার্ভারের ওয়েবসাইটগুলো ধীর হবে না।

অবস্থা দেখার কমান্ড: `sudo -u story /opt/story-factory/venv/bin/python -m sf status`

## খরচের সীমা
- **Modal:** মাসে $30 ফ্রি ক্রেডিট। ৮০% ($24) থেকে মডেল রাখার স্টোরেজ খরচ (~$6.5) বাদ দিলে রেন্ডারের জন্য থাকে ~$17.5। সেটা শেষ হলে সিস্টেম নিজে থেকে থামে, আর নতুন মাসে আবার চালু হয়। spend limit $0, তাই কার্ডে কখনো টাকা কাটবে না।
- **Google Cloud প্রজেক্টে কখনো billing (কার্ড) যোগ কোরো না।** যোগ করলে Gemini-র ব্যবহার বিলযোগ্য হয়ে যায়।
- **Cloudflare:** দিনে 10,000 ফ্রি neuron। সিস্টেম 9,000-এ থামে, আর রাত 00:00 UTC-তে আবার শুরু করে।
- **Gemini:** ফ্রি সীমার মধ্যে চলে। সীমা শেষ হলে Cloudflare ব্যবহার করে।
