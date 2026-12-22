"""MLflow model that serves the exported champion.

MLflow logs this file as the code of the model and runs it when it loads the
model, so it ends by declaring the model instead of only defining it.
"""

import json
from pathlib import Path

import pandas as pd
from mlflow.models import set_model
from mlflow.pyfunc import PythonModel, PythonModelContext

from realtime_scoring import RealtimeParams, score_transactions


class RealtimeFraudModel(PythonModel):
    """Scores transactions with the parameters logged as the `params` artifact."""

    def load_context(self, context: PythonModelContext) -> None:
        """Reads the fitted parameters once, when the endpoint loads the model."""
        params = json.loads(Path(context.artifacts["params"]).read_text())
        self.params = RealtimeParams(**params)

    def predict(
        self,
        context: PythonModelContext,
        model_input: pd.DataFrame,
        params: dict | None = None,
    ) -> pd.DataFrame:
        """Returns the fraud probability and the decision of each transaction."""
        return score_transactions(model_input, self.params)


set_model(RealtimeFraudModel())
