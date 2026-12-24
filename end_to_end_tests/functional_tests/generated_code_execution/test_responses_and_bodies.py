import asyncio

import httpx
import pytest

from end_to_end_tests.functional_tests.helpers import (
    with_generated_client_fixture,
    with_generated_code_import,
    with_generated_code_imports,
)

FILE_CONTENT = b'{"name": "\xc3\xa9"}\r\n'


def _client(client_class, handler):
    client = client_class(base_url="https://api.example.com")
    client.set_httpx_client(httpx.Client(base_url="https://api.example.com", transport=httpx.MockTransport(handler)))
    client.set_async_httpx_client(
        httpx.AsyncClient(base_url="https://api.example.com", transport=httpx.MockTransport(handler))
    )
    return client


@with_generated_client_fixture(
"""
paths:
  /csv:
    get:
      operationId: get_csv
      responses:
        "200":
          description: A file
          content:
            text/csv:
              schema: {"type": "string", "format": "binary"}
  /json:
    get:
      operationId: get_json
      responses:
        "200":
          description: A file
          content:
            application/json:
              schema: {"type": "string", "format": "binary"}
  /pdf:
    get:
      operationId: get_pdf
      responses:
        "200":
          description: A file
          content:
            application/pdf:
              schema: {"type": "string", "format": "binary"}
  /zip:
    get:
      operationId: get_zip
      responses:
        "200":
          description: A file
          content:
            application/zip:
              schema: {"type": "string", "format": "binary"}
""")
@with_generated_code_import(".client.Client")
class TestFileResponses:
    @pytest.mark.parametrize(
        "name,content_type",
        [
            ("get_csv", "text/csv"),
            ("get_json", "application/json"),
            ("get_pdf", "application/pdf"),
            ("get_zip", "application/zip"),
        ],
    )
    def test_file_response_returns_bytes(self, generated_client, Client, name, content_type):
        endpoint = generated_client.import_module(f".api.default.{name}")
        client = _client(
            Client, lambda _: httpx.Response(200, content=FILE_CONTENT, headers={"Content-Type": content_type})
        )

        assert endpoint.sync(client=client).payload.read() == FILE_CONTENT
        assert endpoint.sync_detailed(client=client).parsed.payload.read() == FILE_CONTENT
        assert asyncio.run(endpoint.asyncio(client=client)).payload.read() == FILE_CONTENT


@with_generated_client_fixture(
"""
paths:
  /points:
    post:
      operationId: create_points
      requestBody:
        required: true
        content:
          application/json:
            schema:
              oneOf:
                - $ref: "#/components/schemas/Mapping"
                - type: array
                  items: {"$ref": "#/components/schemas/Mapping"}
      responses:
        "204":
          description: Created
components:
  schemas:
    Mapping:
      type: object
      properties:
        name: {"type": "string"}
    MappingHolder:
      type: object
      properties:
        mapping: {"$ref": "#/components/schemas/Mapping"}
""")
@with_generated_code_imports(".models.Mapping", ".models.MappingHolder")
class TestSchemaNamedMappingAndUnionBody:
    def test_from_dict_annotation_is_not_shadowed(self, Mapping, MappingHolder):
        for model in (Mapping, MappingHolder):
            assert model.from_dict.__func__.__annotations__["src_dict"].__origin__ is not Mapping
        assert MappingHolder.from_dict({"mapping": {"name": "a"}}).mapping == Mapping(name="a")

    def test_union_json_body(self, generated_client, Mapping):
        create_points = generated_client.import_module(".api.default.create_points")
        assert create_points._get_kwargs(body=Mapping(name="a"))["json"] == {"name": "a"}
        assert create_points._get_kwargs(body=[Mapping(name="a")])["json"] == [{"name": "a"}]

    def test_union_json_body_is_not_declared_on_a_subscript(self, generated_client):
        source = (generated_client.output_path / "testapi_client/api/default/create_points.py").read_text()
        assert '_kwargs["json"]:' not in source
