## Fixed
- A CSV or Excel export imports back as it was. Exports put a ' before a text cell a spreadsheet would run as a
  formula, such as a phone number "+49 30 1234567". An import of those formats now drops that ' again, where it used
  to store "'+49 30 1234567" and, with each imported row now validated, refuse it.
