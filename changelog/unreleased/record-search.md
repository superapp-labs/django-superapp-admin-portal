## Security
- The search palette's record search (`UNFOLD["COMMAND"]["search_models"]`) lists a model's records only to someone
  who may view or change that model, as its list requires. With django-unfold 0.111, someone who could only add or
  only delete a model found its records there, through its search fields; 0.112, which this version requires, checks
  the view permission, and a test now holds it to that.
