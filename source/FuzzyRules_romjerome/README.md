# French and Custom Phonetic Filter Rules
Two Person filter rules that find people whose names sound alike: **Phonex (French)**, for French-language names, and **Soundex Custom**, a general-purpose Soundex variant. Both were contributed by Jerome Rapinat and add to the encoders in the [Phonetic Filter Rules](../FuzzyRules/README.md) addon.

![Phonex (French) rule in the Person Filter Editor](media/screenshot.png)

## Where to find them
- In the Person Filter Editor, add a rule and look under General filters for "Phonex (French) match of People with the <names>" or "Soundex Custom match of People with the <names>".
- In the Fuzzy Matching gramplet, both appear in the Encoding system list once this addon is installed.

## Options
- **Name:** the test name to compare against.
- **Match in:** which name fields to compare (surname pieces, given name, call name, nick name, alternate names). The default is the surname pieces and the call name of the preferred name.

## Phonex (French)
Phonex was published by Frederic Brouard in 1999 for French names. It handles accents, silent letters, and nasal sounds, so for example "Garcon" meets "Garçon", "Hugo" meets "Ugo", and "Simon" meets "Simond". It is not the same as the unrelated English algorithm that is also called Phonex.

## Soundex Custom
A Soundex variant with its own consonant groups. It reads PH as F, KN as N and WR as R, and drops GH, so "Philippe" meets "Filipe". It writes letters where classic Soundex writes digits (a code looks like "SMD0"). It was submitted as a French Soundex, but its rules are English spellings, so it is registered under a neutral name until its origin is known.

## Limits
- The "Match in:" option needs a copy of `phonetic_name_parts.py` from the FuzzyRules folder in this folder. Without it, the rules still load but compare the surname only.
- See [DEVELOPER.md](DEVELOPER.md) for what was changed from the submitted code and the questions still to settle.
- Gramps 5.2, 6.0 and 6.1 only.

## Credits
Encoders by Jerome Rapinat. The Phonex algorithm is by Frederic Brouard. Repair and packaging by Claude AI, wish coding by Brian McCullough.

*Written by Claude AI (Anthropic) from wish coding by Brian McCullough.*
