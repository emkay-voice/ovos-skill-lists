# <img src='https://raw.githubusercontent.com/emkay-voice/ovos-skill-lists/main/icon.png' card_color='#7CB342' width='50' height='50' style='vertical-align:bottom'/> Lists

The shopping list and any other list by voice, for OpenVoiceOS.

- *"Put milk and bread on the shopping list"*
- *"What's on the shopping list?"*
- *"Take milk off the list"* – *"We bought milk"*
- *"Clear the shopping list"*
- *"What lists do I have?"*

Without a list named, it is the shopping list (made the first time). Another
list is named with the word for list – *"Put nails on the tools list"*,
*"Sæt søm på listen værktøj"* – so the skill doesn't take every sentence with
a preposition in it ("set the volume to high"). A list that isn't there yet is
made when you say yes.

```
pip install ovos-skill-lists
```

## Where the lists are

The skill only speaks: the lists are
[ovos-PHAL-plugin-calendar](https://github.com/emkay-voice/ovos-PHAL-plugin-calendar)'s
(`ovos.lists.*`), which must be on the device or lent to it.

- **Yours** are kept on the device, or on all your devices with
  [ovos-calendar-plugin-sync](https://github.com/emkay-voice/ovos-calendar-plugin-sync).
- **The family's** are the house's, shared with everyone's devices when the
  house lends them ([peers](https://github.com/emkay-voice/ovos-PHAL-plugin-peers)).
- What [ovos-skill-alerts](https://github.com/OpenVoiceOS/ovos-skill-alerts)'
  todo lists hold can be read too.

Where this skill is installed, leave out alerts' own list intents with
`intents.blacklisted_intents`, so a sentence has one answer (see the
calendar SPEC, part 6).

In Emkay's twelve languages: English, Danish, German, Dutch, French, Spanish,
Italian, Portuguese (Portugal and Brazil), Catalan, Galician and Basque.

Made for [Emkay](https://github.com/emkay-voice/emkay), meant for any
OpenVoiceOS.

## Questions and ideas

Ask, share an idea or show what you made in [Store & Skills](https://github.com/orgs/emkay-voice/discussions/categories/store-skills) in Emkay's discussions – reading needs no account. Something that doesn't work goes in this repo's [issues](https://github.com/emkay-voice/ovos-skill-lists/issues).

## License

Apache-2.0. Made by [emkay-voice](https://github.com/emkay-voice), maintained
by Andreas Lorensen.
