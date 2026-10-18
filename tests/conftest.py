import os
import tempfile

# Must run before any sems.api module is imported: keep test runs away from the real data
# store and force the no-trained-model fallback so results are deterministic.
os.environ["SEMS_BUSINESS_STORE"] = os.path.join(tempfile.mkdtemp(prefix="sems_test_"), "business_state.json")
os.environ["SEMS_MODEL_PATH"] = "models/__nonexistent_for_tests__.zip"
