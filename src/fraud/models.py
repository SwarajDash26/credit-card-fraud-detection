# LightGBM fraud model
import lightgbm as lgb

LGB_BASE = dict(objective="binary", metric="average_precision", learning_rate=0.05,
                subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0,
                n_jobs=-1, verbose=-1, random_state=0)


# With a validation set, stop early on validation AUPRC and return the best number of trees
def train_lightgbm(X, y, params, n_estimators=2000, X_val=None, y_val=None):
    model = lgb.LGBMClassifier(**LGB_BASE, **params, n_estimators=n_estimators)
    if X_val is None:
        model.fit(X, y)
        return model, n_estimators
    model.fit(X, y, eval_set=[(X_val, y_val)], callbacks=[lgb.early_stopping(100, verbose=False)])
    return model, model.best_iteration_
