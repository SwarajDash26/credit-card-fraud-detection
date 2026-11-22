"""Convert the Kaggle Sparkov dataset into our transaction format (schema.py).

Lets the feature, model and evaluation code run on Sparkov first, before the simulator is ready.
Sparkov has no channel, device, AVS or fraud-type columns: fill what can be derived
(e.g. "_net" categories -> online) and leave the rest blank.
"""


def load_sparkov(train_csv, test_csv):
    raise NotImplementedError


def to_schema(sparkov_df):
    raise NotImplementedError
