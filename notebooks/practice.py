from sklearn.datasets import make_classification
from sklearn.model_selection import train_test_split, GridSearchCV, RandomizedSearchCV
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline
from sklearn.linear_model import SGDClassifier
from sklearn.metrics import accuracy_score

# Dataset banate hain
X, y = make_classification(n_samples=1000, n_features=15, random_state=42)
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

# Pipeline: Pehle Scaling, phir Gradient Descent based Classifier
pipe = Pipeline([
    ('scaler', StandardScaler()),
    ('model', SGDClassifier(loss='log_loss', random_state=42))
])

# Hyperparameters grid (Notice 'model__' prefix pipeline ke liye)
param_grid = {
    'model__learning_rate': ['constant', 'optimal', 'adaptive'],
    'model__eta0': [0.1, 0.01, 0.001, 0.0001],  # Initial Learning Rate
    'model__alpha': [0.0001, 0.001, 0.01]       # Regularization strength
}

# GridSearchCV with 5-Fold Cross Validation
grid = GridSearchCV(pipe, param_grid, cv=5, scoring='accuracy', n_jobs=-1)
grid.fit(X_train, y_train)

print("Best Hyperparameters:", grid.best_params_)
print(f"Best CV Accuracy: {grid.best_score_:.4f}")

# Test set par final evaluation
y_pred = grid.best_estimator_.predict(X_test)
print(f"Test Set Accuracy: {accuracy_score(y_test, y_pred):.4f}")