# Descendant Count (Lazy)

A gramplet that lists people with the number of descendants each one has. It is a fork of the Descendant Count gramplet by Douglas S. Blank and Paul Culley, made for large trees. It counts only the people you choose to see, remembers the counts, and recounts only what an edit can change.

![Descendant Count (Lazy), undocked, showing Families of active family sorted by birth year](media/screenshot.png)

## Adding the gramplet

1. Open a view in the People, Relationships or Families category.
2. Right-click the tabs of the sidebar or bottombar.
3. Choose **Add a gramplet**, then **Descendant Count (Lazy)**.

## Choosing who is counted

The menu at the top of the gramplet chooses which people are listed and counted:

![the scope menu](media/menu.png)

- **On screen** (the default): the people visible in the main view. When you scroll, the counts follow after a short pause. The list keeps the order of the main view. In a view with no person list, the active family is shown instead.
- **Active family**: the active person, with parents, siblings, spouses and children.
- **Families of active family**: the people of the active family, each with their own parents, siblings, spouses and children.
- **Everyone**: every person in the tree. On a large tree this takes a while the first time, but the counts are remembered afterwards.

The choice is saved for the next session.

## In the Families views

The Families views list families, not people, so the choices work from families:

- **On screen**: the father, mother and children of each family visible in the main view. A person who belongs to more than one of those families is listed once.
- **Active family**: the father, mother and children of the selected family. The list follows when you select another family.
- **Families of active family**: those people, each with their own parents, siblings, spouses and children.
- **Everyone**: the same as in the other views.

## The list

- **Person**: the name, with the Gramps ID in brackets.
- **Descendants**: the number of descendants. A count still being worked out shows "…". A person who appears more than once in a line of descent (pedigree collapse) is counted once.
- **Birth**: the year of birth. When there is no birth date, the year of a christening or baptism is shown in italics, as in other Gramps lists.

The two family choices are sorted by birth date, oldest first, with people with no date at the bottom. Click a column heading to sort by that column instead.

## Using the list

- **Click** a row to make that person the active person. The row stays highlighted when the list is refreshed. In the Families views, the selected family does not change.
- **Double-click** a row to open the person editor. The active person does not change.

## Why it is quicker on large trees

- Only the chosen people are counted, in short steps, so Gramps stays responsive.
- Counts are kept until an edit could change them. After an edit, only the changed people and their ancestors are counted again, and only when they are shown.
- Counting pauses while Gramps is loading a view, so switching views is not slowed down.

## Credits

Based on the Descendant Count gramplet by Douglas S. Blank, Serge Noiraud and Paul Culley.

*Written by Claude AI (Anthropic) from wish coding by Brian McCullough.*
