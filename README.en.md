# Daily Note

[中文](README.md) · **English** · [Download the skill](https://github.com/doublesq97-ui/su-daily-note/releases/latest/download/su-daily-note.zip) · [MIT](LICENSE)

**Pick up where you left off, even in a new chat.**

Daily Note is an agent skill that saves progress in your own Markdown files or Obsidian vault. At the end of the day, it can also write a separate checklist for tomorrow.

Imagine you're organizing a book fair. A few days later, you open a new conversation and ask `$su-daily-note Where did I leave off?`

> Open the exhibitor list and resume checking the map at booth 9. You finished booths 1–8 and sent the signs to the printer.

## Try it or install it

[Download the ZIP](https://github.com/doublesq97-ui/su-daily-note/releases/latest/download/su-daily-note.zip) and extract the `su-daily-note` folder.

- **Preview without writing files.** Give an assistant with local file access the folder and ask it to follow [SKILL.md](SKILL.md) to preview a progress note for this chat without saving anything.
- **Install for Codex.** Move the whole folder into your [personal skills directory](https://developers.openai.com/codex/skills/). Check that the file is at `~/.agents/skills/su-daily-note/SKILL.md`. Restart Codex if Daily Note doesn't appear.

The skill instructions are in Chinese. You can ask a multilingual assistant to use the skill in English.

## First use

Ask `$su-daily-note Save the progress from this chat.` The assistant will ask where to save the note, how to name it, when your day starts, and whether you want a separate checklist. You can answer in one message.

> Remember my preferences. Use my Obsidian vault at `~/Notes`. Save notes under `Journal/YYYY-MM/YYYY-MM-DD.md`. Start the day at 04:00 in America/New_York. Save tomorrow’s checklist as Markdown checkboxes in `Tasks/YYYY-MM-DD.md`.

You can keep next steps in the note alone. Saved preferences live in `~/.config/su-daily-note/preferences.md`. Say “just this once” to use temporary preferences.

## Four useful requests

| Ask your assistant | What happens |
| --- | --- |
| `$su-daily-note Save the progress from this chat.` | Saves one entry. Later updates to the same chat and topic on that workday go in the same place. |
| `$su-daily-note Close out my day.` | Combines available progress, marks the day closed and optionally writes tomorrow’s checklist. |
| `$su-daily-note Correct the February 29 summary. I checked through booth 10. Update the checklist too.` | Revises the requested items. A note-only correction leaves the separate checklist alone. |
| `$su-daily-note Where should I start?` | Reads recent progress and relevant tasks, then suggests a concrete first step without editing anything. |

Save each relevant chat before closing out the day. The assistant can only summarize material it can access.

At 02:00 on March 1, 2028, the 04:00 cutoff puts your note on February 29 and the checklist on March 1. If the map is checked through booth 8, the signs are ready to send and the exhibitor list is already archived, you get two tasks.

- [ ] Open the exhibitor list and resume checking the map at booth 9.
- [ ] Send the approved signs to the printer.

Check off the second item and the assistant can pick up at booth 9. If everything is finished and there is no agreed next step, it skips the empty checklist.

## Files and privacy

- The local helper uses Python 3.9+ and system time zone data. On macOS it uses the built-in `cp` to preserve metadata. Without Python, the assistant can use its own file tools if it can safely merge and verify edits.
- HTML comments mark the boundaries of managed Markdown sections. Keep these markers when editing by hand. Closed days require an explicit correction.
- Other apps depend on the assistant’s connections and permissions. If it cannot safely write, it provides a copyable draft. If only the checklist failed, ask it to retry that checklist after access is restored.
- The helper makes no network requests. Your assistant and any connected services still process the content they read. Grant access only to the locations you want them to use.

## Tests and feedback

Run `python3 -B -m unittest discover -s tests` from the extracted directory. The tests use temporary files and cover workday boundaries, repeated writes, competing edits, closed notes and failed saves.

[Report issues](https://github.com/doublesq97-ui/su-daily-note/issues) with your OS, assistant, expected result and a fictional example. Keep real notes, preferences and credentials private.

Released under the [MIT License](LICENSE).
