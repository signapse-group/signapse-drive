"""Raw model only. Android policy is in IntentVi.kt."""
import sys
from data import HERE
from predict import IntentVI

if __name__ == "__main__":
    model = IntentVI(HERE / "models")
    for text in sys.argv[1:]:
        print(model.predict(text))

