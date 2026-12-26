# Garmin + Claude: getting started

This lets Claude look at your Garmin data (sleep, recovery, runs, training)
and make workouts that show up on your watch. It takes about 15 minutes,
once. You'll copy a few lines into the Terminal app; you don't need to
understand them.

**You'll need two files** (you may have been sent both):

- `garmin-mcp.dxt`: the Garmin connector (step 3 says where to get it).
- `garmin-connect.zip`: the Garmin skill, which teaches Claude how to use
  it well (step 4).

**Good to know first:**

- It uses a free, open-source connector made by volunteers, not by Garmin.
  It runs on your Mac and uses your own Garmin login.
- Garmin sometimes changes things and breaks connectors like this one.
  If it stops working one day, that's probably why, not something you did.
- Claude asks before it changes anything in your Garmin account.

## Step 1: Install a helper (uv)

1. Open **Terminal** (press ⌘ Space, type `Terminal`, press Return).
2. Paste this line and press Return:

   ```sh
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

3. When it finishes, quit Terminal (⌘ Q) and open it again.

## Step 2: Log in to Garmin

1. In Terminal, paste this and press Return:

   ```sh
   uvx --python 3.12 --from git+https://github.com/Taxuspt/garmin_mcp garmin-mcp-auth
   ```

2. Type your Garmin email and password when asked. (The password stays
   invisible while you type. That's normal.)
3. If Garmin sends you a code by email or text, type it in.
4. When it says it succeeded, you can close Terminal. You'll redo this
   step about every six months, when Claude says it can't log in.

## Step 3: Add Garmin to Claude

1. Download **garmin-mcp.dxt** from
   <https://github.com/Taxuspt/garmin_mcp/releases> (under "Assets").
2. Double-click the downloaded file. Claude opens and asks to install it.
   It warns that the extension gets access to everything on your computer
   and isn't verified by Anthropic. Claude shows that for every add-on of
   this kind: it's a small program that runs on your Mac, like any app you
   install. This one is open source, widely used, and only talks to
   Garmin. Click **Install**, and leave the email and password boxes
   empty.
3. Quit Claude completely (⌘ Q) and open it again. In **Settings →
   Plugins**, "Garmin Connect" now shows as an active connector.

## Step 4: Add the Garmin skill

This teaches Claude how to use Garmin well.

1. In Claude: **Settings → Capabilities**, and turn on **Code execution
   and file creation**.
2. Go to **Settings → Plugins**, click **Add plugin** (top right), then
   **Upload plugin**, and drop in (or choose) the `garmin-connect.zip` file
   you were sent.
3. Quit Claude (⌘ Q) and open it again, so the skill shows up.

## Step 5: Try it

Start a new chat and ask:

> What Garmin watch do I have, and how did I sleep last night?

The first time, Claude asks permission to use the Garmin tools: allow it.

Then try things like:

- "How has my sleep and recovery been this month?"
- "Make me a 20-minute run/walk workout for tomorrow and send it to my
  watch."
- "Build a bodyweight circuit: 3 rounds of push-ups, a 30-second plank and
  squats."

Workouts reach your watch the next time it syncs: open the Garmin Connect
app on your phone. On the watch, a workout Claude *sent* is in your
workouts list; one it *scheduled* for a day is with that day's scheduled
workouts.

## If something goes wrong

Ask Claude! Say what happened (for example "Claude says it has no Garmin
tools"). It has instructions for fixing the common problems. If it can't
fix it, send a screenshot to the person who gave you this.
