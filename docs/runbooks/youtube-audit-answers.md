# YouTube API audit: answers to paste

Form: https://support.google.com/youtube/contact/yt_api_form
(choose "I would like to request an API audit / quota extension")

| Field | Answer |
|---|---|
| Google Cloud project number | 161307747454 |
| OAuth client ID | 161307747454-7e6k60h950d8qj327v136rmo6omk2un4.apps.googleusercontent.com |
| Channel | Fading Light Tales — https://www.youtube.com/channel/UCV6vyhwchH-miOI5T5X3MJA |
| Website | https://story.riaznur.com |
| Privacy policy | https://story.riaznur.com/privacy.html |
| Terms of service | https://story.riaznur.com/terms.html |
| Who uses the app | Only me, the channel owner. No other users can sign in. |
| API services used | YouTube Data API v3: videos.insert, thumbnails.set, channels.list, search.list |
| Scopes | youtube.upload, youtube |
| Quota needed | The default 10,000 units/day is enough (about 1 upload a day plus a weekly upload). |

## "Describe your use case"

Fading Light Tales is my own channel of short animated stories (folktales and true stories, Studio Ghibli
inspired art, AI narration). I wrote a private tool that runs on my own server. Once a day it uploads one
finished video to my own channel with videos.insert, and sets a custom thumbnail with thumbnails.set.
It only ever signs in to my own channel with my own OAuth token; there are no other users and no public
sign-in. search.list is used with an API key to read public titles of popular animated story videos
(no personal data), to help choose story topics. Every upload is marked as containing altered or
synthetic content and says in the description that it is illustrated and narrated with AI.

## "How do you store and use data"

The only data is my own OAuth refresh token, stored on my server with owner-only file permissions.
No data from other YouTube users is collected, stored, or shared. Public search results are kept for
one day as a list of titles and then overwritten.
