# YouTube API audit: update and answers

The audit for project 161307747454 is under review, and it was filed with answers about content the channel no longer makes.

## The update to send

Reply to the compliance review email with this:

> Subject: Update to our compliance review, project 161307747454
>
> Hello,
>
> Please update our pending review. The channel has changed direction since I filed it. It no longer makes animated stories.
> The channel (https://www.youtube.com/channel/UCV6vyhwchH-miOI5T5X3MJA) now makes long-form, data-driven explainer videos,
> and the tool has been rebuilt for that.
>
> Use case: Analytics & Reporting. I also request the derived-metrics opt-in for it, described below.
>
> What the tool does:
> 1. It uploads videos to my own channel as private, sets their thumbnails, and makes them public only after I approve each one.
> 2. It reads my own channel's analytics and reports, to learn what works.
> 3. With an API key, it reads public titles and view counts of videos in my subject area, and calculates internal scores such as a
>    video's views against its channel's median. These scores decide what my channel makes next. They are shown only to me and never published.
>    Until this use case is accepted, this data is refreshed or deleted within 30 days.
>
> It is a private tool. I am the only person who signs in, on my own channel. There are no other users.
>
> My website, privacy policy and terms have been updated to match:
> https://story.riaznur.com
> https://story.riaznur.com/privacy.html
> https://story.riaznur.com/terms.html
>
> Thank you.

## Answers for the form, if a new one is asked for

Form: https://support.google.com/youtube/contact/yt_api_form

| Field | Answer |
|---|---|
| Google Cloud project number | 161307747454 |
| OAuth client ID | 161307747454-7e6k60h950d8qj327v136rmo6omk2un4.apps.googleusercontent.com |
| Channel | https://www.youtube.com/channel/UCV6vyhwchH-miOI5T5X3MJA |
| Website | https://story.riaznur.com |
| Privacy policy | https://story.riaznur.com/privacy.html |
| Terms of service | https://story.riaznur.com/terms.html |
| Who uses the app | Only me, the channel owner. No other users can sign in. |
| Use case | Analytics & Reporting |
| API services used | YouTube Data API v3 (videos.insert, videos.update, videos.delete, videos.list, thumbnails.set, channels.list, search.list), YouTube Analytics API, YouTube Reporting API |
| Scopes | youtube.upload, youtube, yt-analytics.readonly, yt-analytics-monetary.readonly |
| Quota needed | The default is enough |
