# Using Mealgrid

Sign in at `/login` with the seeded demo account (`cenius@cenius.ai` /
`cenius`), or create your own account — a new household starts with the same
10-meal library, an empty week and an empty pantry.

## Check the dashboard

`/dashboard` is the at-a-glance view of the current week: planned meals out of
21 slots (compared with last week), servings on the grid, shopping items per
aisle, skipped pantry staples, and the next few meals coming up. Each panel
links to the detailed screen behind it.

## Plan the week

1. `/` opens the current week: seven day columns, three meal rows.
2. In any empty cell, pick a meal from the dropdown. The servings box fills in
   with that recipe's base servings; change it if you are feeding more or fewer
   people. Press **Add**.
3. The cell now shows the meal, its servings and the scale factor (for example
   `×1½` when a 4-serving recipe is planned for 6).
4. Change the number in a filled cell and press **Save** to rescale it — the
   value survives a reload.
5. **Remove** clears the cell. Adding a second meal to the same day and slot
   replaces the first one (a slot holds one meal).
6. **Previous week** / **Next week** move through the calendar; the selected
   week is always in the URL (`/?week=2026-11-23`), so a week can be
   bookmarked or shared.

## Shop from the list

1. `/shopping-list` (or **Shopping list for this week** on the plan page) shows
   every ingredient for that same week.
2. Ingredients are grouped by aisle, one line each, with quantities summed
   across all meals and scaled by each meal's servings.
3. The small text under each ingredient lists the meals that need it.
4. The same Previous / Next week links work here, so you can shop a future week.
5. A week with nothing planned shows an empty state with a link back to the plan.

## Manage pantry staples

1. `/pantry` lists what you always keep at home.
2. Type a name (for example `Olive oil`) and press **Add staple**.
3. Anything on this list is skipped on every shopping list — the list page shows
   a “pantry staples skipped” note so you can see it working.
4. Matching ignores case and extra spaces: `olive oil` will not be added twice.
5. **Remove** puts the ingredient straight back on the next shopping list.

## Sign out

**Sign out** in the header deletes the session row on the server and returns you
to the sign-in page; the old cookie is cleared, so the browser back button will
not restore a signed-in page.

## A suggested first run

1. Sign in as the demo account and look at this week — it is already partly
   planned.
2. Change the servings on Tuesday's dinner from 4 to 6 and reload: it sticks.
3. Open the shopping list and find the scaled quantities.
4. Add `Chickpeas` to the pantry, then reload the shopping list: it disappears
   from the Pantry aisle.
5. Add a meal to an empty slot, then press Next week — the two weeks are
   independent.
