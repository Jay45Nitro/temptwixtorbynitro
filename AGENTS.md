# NitroTwixtor publishing rules

Start from current main. Preserve unrelated live changes and existing artwork. Publish only with a non-force update checked against the parent SHA.

Keep character directories visible on franchise pages. Keep each character at a stable URL with relevant clips only, one video per row at every viewport. Preserve every original watch link, download URL and hash target. Keep clips and packs visible below the character chooser.

When changing clips, update .github/character-catalog.json aliases and source hubs as needed. Run .github/build-character-pages.py on a clean copy of the site using .github/character-catalog.json. Refresh the checked-in HTML snapshots for affected hubs and characters. Never replace the build script, character-pages.css or character-browser.js with older copies. Check both The Boys hubs, Naruto, Homelander and each affected page after publishing. Verify character links, one-column layout and matching downloads. Keep deployment checks active.
