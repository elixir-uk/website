#!/usr/bin/env bash
# Tells someone by email when the site could not be published, or was published with a problem.
# Run by the "alert" job in .github/workflows/deploy.yml. The email is sent by a Google script, at $ALERT_URL.
set -euo pipefail
title="The website needs attention"
[ "${TEST:-}" = true ] && title="Test: the website's error emails work"

if [ "${TEST:-}" = true ]; then
  text="This is a test. When the website can't be published, an email like this one says what went wrong."
elif [ "$BUILD" = failure ]; then
  text="The website was not updated. The last published version is still online."
  if [ -s problems.md ]; then
    text="$text"$'\n\nWhat to fix:\n'"$(head -c 5000 problems.md)"
  fi
elif [ "$DEPLOY" = failure ]; then
  text="The website was built, but GitHub could not publish it. The last published version is still online. Run the workflow again; if it keeps failing, check githubstatus.com."
elif [ "$SOURCE" = copy ]; then
  text="The website was published from its own copy of the records, because Baserow could not be read. Changes made in Baserow are not showing. Check that Baserow is up and that the BASEROW_TOKEN secret still works, then run the workflow again."
elif [ "$SAVE" = failure ]; then
  text="The website was published, but its copy of Baserow or the monthly zip could not be saved."
else
  text=""
fi

[ -z "$text" ] && exit 0     # all well

if [ -z "${ALERT_URL:-}" ]; then echo "::error::No email was sent: the ALERT_URL secret is missing"; exit 1; fi
answer=$(jq -n --arg subject "$title" --arg text "$text"$'\n\n'"See the run: $RUN" '{subject: $subject, text: $text}' |
  curl -sSL --max-time 60 -H 'Content-Type: application/json' --data-binary @- "$ALERT_URL") || answer="no answer"
if [ "$answer" != sent ]; then echo "::error::No email was sent: the Google script answered \"$(head -c 200 <<<"$answer" | tr '\n' ' ')\""; exit 1; fi
echo "Email sent"
