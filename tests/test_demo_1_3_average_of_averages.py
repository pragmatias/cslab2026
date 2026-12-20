"""Demo 1.3: replays the illustrative example examples/demo_1_3_average_of_averages.py (no claim).
It must run and write its output."""
import demo_1_3_average_of_averages


def test_runs(output_dir):
    result = demo_1_3_average_of_averages.run(output_dir)
    assert result["daily_sales_rows"] > 0
