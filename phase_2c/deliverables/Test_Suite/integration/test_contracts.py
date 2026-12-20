import fastjsonschema
import pytest
from conftest import ENGINE
from decision_engine.api import TOOLS, call_tool
from decision_engine.codec import read
from decision_engine.engine import Archive, Engine


@pytest.mark.parametrize("name", list(TOOLS))
def test_contract(name, tmp_path, snap, demo):
    e = Engine(snap, archive=Archive(tmp_path / "calls.sqlite3"))
    e.evaluate(demo)
    doc = read(ENGINE / "tool_contracts" / (name + ".json"))
    validate = fastjsonschema.compile(doc["input_schema"], use_default=False)
    validate(doc["example_input"])
    with pytest.raises(fastjsonschema.JsonSchemaException):
        validate({})
    result = call_tool(name, doc["example_input"], engine=e).model_dump(mode="json")
    fastjsonschema.compile(doc["output_schema"], use_default=False)(result)
    assert result == doc["example_output"]
    assert doc["focus"] in result
