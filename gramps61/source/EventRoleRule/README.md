# Events with Participants in a Role
An Event filter rule that finds Events in which a Person or Family takes part in a chosen Role, such as Primary, Witness, Godparent, or a custom Role used in the tree.

![Event Role rule in the Event Filter Editor](media/screenshot.png)

## Where to find it
In the Event Filter Editor (Events view > Edit > Define filter, or the filter sidebar), add a rule and choose General filters > Events with participants in the <role>.

## Options
- **Role:** the standard Event Roles plus any custom Roles found in this Family Tree.
- **Participant:** Person or family, Person, or Family. This limits which kind of event reference is checked.

## Examples
- All Events that have at least one Witness: Role = Witness, Participant = Person.
- Marriages where a Family is recorded in a Role other than Family: Role = the custom Role, Participant = Family.
- Combine with other Event rules (for example "Events with a particular type") to find all Baptisms that list a Godparent.

## How it works
When the filter runs, the rule reads the event references of every Person and every Family once and remembers the Events that match. Each Event is then a quick lookup. The saved filter stores the Role and Participant in a form that does not depend on the interface language.

## Limits
- The rule also works in command line filters, but the Role and Participant selectors need the Gramps interface.
- Gramps 5.2, 6.0 and 6.1 only.

*Written by Claude AI (Anthropic) from wish coding by Brian McCullough.*
