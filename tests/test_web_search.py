from contextlib import nullcontext
import json
import subprocess
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import httpx

from somi import main
from somi.lifecycle import Lifecycle
from somi.tools import web_search


class WebSearchTests(unittest.TestCase):
    def test_lookup_matches_spelled_public_name_and_leaves_private_chat_alone(self):
        self.assertEqual(web_search.query_for("Could you tell me a little bit about "
                                             "Example Connects C-O-N-N-E-X in Dayton, Ohio?"),
                         "Example Connex in Dayton, Ohio")
        self.assertEqual(web_search.query_for("Look up the public library's hours"), "the public library's hours")
        self.assertEqual(web_search.query_for("What can you tell me about Prime and data centers in Dallas, Texas?"),
                         "Prime and data centers in Dallas, Texas")
        self.assertIsNone(web_search.query_for("What can you tell me about my neighbor in Dallas, Texas?"))
        self.assertIsNone(web_search.query_for("Tell me about my neighbor in Dayton, Ohio."))
        self.assertIsNone(web_search.query_for("Tell me about notes in a file, section two."))
        self.assertIsNone(web_search.query_for("Tell me a story about rain."))

    def test_cited_stream_excludes_credentials_and_markup_from_spoken_reply(self):
        def event(content):
            return "data: " + json.dumps({"choices": [{"delta": {"content": content}}]}) + "\n\n"

        citation = '<citation>{"url": "https://example.org/about", "number": 1}</citation>'
        invalid = '<citation>{"url": "file:///secret"}</citation>'
        stream = event("**Example** builds rail networks.") + event(citation + invalid) + "data: [DONE]\n\n"

        def handle(request):
            self.assertEqual(str(request.url), web_search.ENDPOINT)
            self.assertEqual(request.headers["X-Subscription-Token"], "synthetic-key")
            body = json.loads(request.content)
            self.assertEqual(len(body["messages"]), 1)
            self.assertIn("Example in Dayton, Ohio", body["messages"][0]["content"])
            self.assertTrue(body["enable_citations"])
            return httpx.Response(200, text=stream)

        http_client = httpx.Client(transport=httpx.MockTransport(handle))
        with patch.object(web_search.httpx, "Client", return_value=http_client):
            self.assertEqual(web_search._answer("synthetic-key", "Example in Dayton, Ohio"),
                             ("Example builds rail networks.", ("https://example.org/about",)))
        self.assertEqual(web_search._parse_answer("An assertion without a citation.")[1], ())

    def test_disabled_and_missing_key_send_no_request(self):
        with patch.object(web_search, "_answer") as answer:
            with patch.object(web_search.settings, "get", return_value="false"):
                self.assertIn("off", next(web_search.WebTurn("example").chunks()))
            with (patch.object(web_search.settings, "get", side_effect=_settings(backend="brave")),
                  patch.dict(web_search.os.environ, {"SOMI_WEB_SEARCH_API_KEY": ""}),
                  patch.object(web_search.credentials, "read", return_value="")):
                self.assertIn("open in my browser", next(web_search.WebTurn("example").chunks()))
            answer.assert_not_called()

    def test_deepseek_search_uses_builtin_tool_and_validated_annotations(self):
        def handle(request):
            self.assertEqual(str(request.url), "https://api.deepseek.com/chat/completions")
            self.assertEqual(request.headers["Authorization"], "Bearer existing-key")
            body = json.loads(request.content)
            self.assertEqual(len(body["messages"]), 1)
            self.assertEqual(body["tools"], [{"type": "deepseek_web_search"}])
            self.assertEqual(body["thinking"], {"type": "disabled"})
            return httpx.Response(200, json={"choices": [{
                "finish_reason": "stop",
                "message": {"content": "Example builds rail networks.", "annotations": [
                    {"type": "url_citation", "url_citation": {"url": "https://example.org/about"}},
                    {"type": "url_citation", "url_citation": {"url": "file:///private"}},
                ]},
            }]})

        http_client = httpx.Client(transport=httpx.MockTransport(handle))
        values = {("web_search", "enabled"): "true", ("tools", "mode"): "auto",
                  ("web_search", "backend"): "auto",
                  ("llm", "backend"): "api", ("llm", "base_url"): "https://api.deepseek.com/v1",
                  ("llm", "api_key"): "existing-key"}
        turn = web_search.WebTurn("Example in Dayton, Ohio")
        with (
            patch.object(web_search.settings, "get", side_effect=lambda section, key: values[section, key]),
            patch.object(web_search.httpx, "Client", return_value=http_client),
            patch.object(web_search.credentials, "read") as separate_key,
        ):
            self.assertEqual(list(turn.chunks()), ["Example builds rail networks."])
        self.assertEqual(turn.sources, ("https://example.org/about",))
        separate_key.assert_not_called()

    def test_custom_endpoint_never_uses_deepseek_key_for_search(self):
        values = {("web_search", "enabled"): "true", ("tools", "mode"): "auto",
                  ("web_search", "backend"): "brave",
                  ("llm", "backend"): "api", ("llm", "base_url"): "https://api.deepseek.com.example.org"}
        with (
            patch.object(web_search.settings, "get", side_effect=lambda section, key: values[section, key]),
            patch.dict(web_search.os.environ, {"SOMI_WEB_SEARCH_API_KEY": "separate-key"}),
            patch.object(web_search, "_deepseek_answer") as deepseek,
            patch.object(web_search, "_answer", return_value=("Grounded answer.", ("https://example.org/",))) as brave,
        ):
            self.assertEqual(list(web_search.WebTurn("example").chunks()), ["Grounded answer."])
        deepseek.assert_not_called()
        brave.assert_called_once_with("separate-key", "example")

    def test_voice_turn_shows_sources_in_activity_without_chat_provider(self):
        control = Lifecycle()
        with (
            patch.object(main, "record_until_silence", return_value=SimpleNamespace(size=1)),
            patch.object(main, "transcribe", return_value="Look up Example in Dayton, Ohio."),
            patch.object(main, "monitor_response", return_value=nullcontext(None)),
            patch.object(main, "speak", side_effect=lambda chunks, *_args, **_kwargs: bool(list(chunks))),
            patch.object(main, "stream_chat") as regular_chat,
            patch.object(web_search.settings, "get", side_effect=_settings(backend="brave")),
            patch.dict(web_search.os.environ, {"SOMI_WEB_SEARCH_API_KEY": "synthetic-key"}),
            patch.object(web_search, "_answer", return_value=("Example builds networks.", ("https://example.org/",))),
        ):
            self.assertTrue(main.run_turn(Mock(), control=control))
        regular_chat.assert_not_called()
        turn = control.request({"op": "conversation"})["turns"][0]
        self.assertEqual(turn["sources"], ["https://example.org/"])
        self.assertNotIn("sources", control.request({"op": "status"})["state"])

    def test_explicit_ddgs_and_non_deepseek_auto_use_keyless_search(self):
        for search_backend, chat_backend, endpoint in (
            ("ddgs", "api", "https://api.deepseek.com"),
            ("auto", "api", "https://example.net/v1"),
            ("auto", "local", "http://127.0.0.1:8080/v1"),
        ):
            with (
                self.subTest(search_backend=search_backend, chat_backend=chat_backend),
                patch.object(web_search.settings, "get",
                             side_effect=_settings(backend=search_backend, api=chat_backend, endpoint=endpoint)),
                patch.object(web_search, "_deepseek_answer") as deepseek,
                patch.object(web_search, "_ddgs_answer",
                             return_value=("Grounded answer.", ("https://example.org/",))) as ddgs,
            ):
                self.assertEqual(list(web_search.WebTurn("example").chunks()), ["Grounded answer."])
                ddgs.assert_called_once_with("example", None)
                deepseek.assert_not_called()

    def test_auto_tries_ddgs_when_deepseek_returns_no_sources(self):
        with (
            patch.object(web_search.settings, "get",
                         side_effect=_settings(api="api", endpoint="https://api.deepseek.com")),
            patch.object(web_search, "_deepseek_answer", return_value=("No citations.", ())) as deepseek,
            patch.object(web_search, "_ddgs_answer",
                         return_value=("Grounded answer.", ("https://example.org/",))) as ddgs,
        ):
            self.assertEqual(list(web_search.WebTurn("example").chunks()), ["Grounded answer."])
            deepseek.assert_called_once_with("synthetic-key", "example")
            ddgs.assert_called_once_with("example", None)

    def test_ddgs_summary_sends_only_numbered_snippets_and_validates_citations(self):
        hit = {"title": "Example", "url": "https://example.org/", "snippet": "Example builds networks."}
        client = Mock()
        client.__enter__ = Mock(return_value=client)
        client.__exit__ = Mock(return_value=False)
        create = client.with_options.return_value.chat.completions.create
        create.return_value.choices = [SimpleNamespace(
            finish_reason="stop", message=SimpleNamespace(content='{"answer":"Example builds networks.","sources":[1,99]}')
        )]
        with (
            patch.object(web_search, "_ddgs_hits", return_value=[hit]),
            patch("somi.llm.get_llm_client", return_value=client),
            patch.object(web_search.settings, "get", return_value="test-local-model"),
        ):
            self.assertEqual(web_search._ddgs_answer("Example", None),
                             ("Example builds networks.", ("https://example.org/",)))
        messages = create.call_args.kwargs["messages"]
        self.assertEqual(len(messages), 2)
        self.assertEqual(json.loads(messages[1]["content"]),
                         {"lookup": "Example", "excerpts": [{"id": 1, "title": "Example", "snippet": hit["snippet"]}]})
        self.assertNotIn(hit["url"], str(messages))

    def test_worker_does_not_inherit_api_credentials_and_terminates_on_cancel(self):
        worker = Mock(returncode=None)
        worker.__enter__ = Mock(return_value=worker)
        worker.__exit__ = Mock(return_value=False)
        worker.poll.return_value = None
        worker.communicate.side_effect = [subprocess.TimeoutExpired("worker", .2), (b"", b"")]
        check = Mock(side_effect=[None, None, main.TurnCancelled])
        with (
            patch.object(web_search.subprocess, "Popen", return_value=worker) as launch,
            patch.dict(web_search.os.environ, {"DEEPSEEK_API_KEY": "private", "SOMI_LLM_API_KEY": "private"}),
            self.assertRaises(main.TurnCancelled),
        ):
            web_search._ddgs_hits("Example", check)
        self.assertNotIn("DEEPSEEK_API_KEY", launch.call_args.kwargs["env"])
        self.assertNotIn("SOMI_LLM_API_KEY", launch.call_args.kwargs["env"])
        worker.kill.assert_called_once()

    def test_browser_offer_requires_confirmation_and_uses_selected_engine(self):
        control = Lifecycle()
        search = web_search.WebConversation()
        with (
            patch.object(main, "record_until_silence", return_value=SimpleNamespace(size=1)),
            patch.object(main, "transcribe", side_effect=["Look up Example & Co.", "Yes"]),
            patch.object(main, "monitor_response", return_value=nullcontext(None)),
            patch.object(main, "speak", side_effect=lambda chunks, *_args, **_kwargs: bool(list(chunks))),
            patch.object(web_search.settings, "get", side_effect=_settings(backend="ddgs", engine="google")),
            patch.object(web_search, "_ddgs_answer", side_effect=TimeoutError),
            patch.object(main.webbrowser, "open", return_value=True) as open_browser,
        ):
            self.assertTrue(main.run_turn(Mock(), control=control, search=search))
            open_browser.assert_not_called()
            turn = control.request({"op": "conversation"})["turns"][0]
            url = "https://www.google.com/search?q=Example+%26+Co"
            self.assertEqual(turn["browserUrl"], url)
            self.assertTrue(main.run_turn(Mock(), control=control, search=search))
        open_browser.assert_called_once_with(url, new=2)
        self.assertFalse(search.browser.take("yes"))

    def test_voice_search_reuses_the_subject_for_follow_ups_in_the_same_conversation(self):
        lookup = "Tell me a little bit about Example Connects C-O-N-N-E-X in Dayton, Ohio."
        ownership = "Yes, do they own the data centers or are they being contractors for someone else?"
        locations = "Where are their offices?"
        personal = "Do they have my address?"
        control = Lifecycle()
        search = web_search.WebConversation()
        with (
            patch.object(main, "record_until_silence", return_value=SimpleNamespace(size=1)),
            patch.object(main, "transcribe", side_effect=[
                lookup, ownership, locations, "Stop", ownership, lookup, personal, locations, "Stop",
            ]),
            patch.object(main, "monitor_response", return_value=nullcontext(None)),
            patch.object(main, "speak", side_effect=lambda chunks, *_args, **_kwargs: bool(list(chunks))),
            patch.object(main, "stream_chat", side_effect=lambda _: nullcontext(["Chat reply."])) as chat,
            patch.object(web_search.settings, "get", side_effect=_settings(backend="ddgs")),
            patch.object(web_search, "_ddgs_answer",
                         return_value=("Grounded answer.", ("https://example.org/",))) as ddgs,
        ):
            main.conversation(Mock(), 5, control=control, search=search)
            self.assertEqual(control.request({"op": "conversation"})["turns"][0]["question"], locations)
            main.conversation(Mock(), 5, control=control, search=search)

        subject = "Example Connex in Dayton, Ohio"
        self.assertEqual([call.args[0] for call in ddgs.call_args_list], [
            subject,
            f"{subject}: {ownership.removeprefix('Yes, ')}",
            f"{subject}: {locations}",
            subject,
        ])
        self.assertEqual([call.args[0] for call in chat.call_args_list], [ownership, personal, locations])

    def test_indirect_follow_up_survives_silence_but_expires(self):
        subject = "Example Connex in Dayton, Ohio"
        question = "Do you know if they are subcontractors or contractors or do they own their data centers?"
        search = web_search.WebConversation()
        with (
            patch.object(main, "record_until_silence", side_effect=[SimpleNamespace(size=size)
                                                                  for size in (1, 0, 1, 0, 1, 0)]),
            patch.object(main, "transcribe", side_effect=[f"What can you tell me about {subject}?", question, question]),
            patch.object(main, "monitor_response", return_value=nullcontext(None)),
            patch.object(main, "speak", side_effect=lambda chunks, *_args, **_kwargs: bool(list(chunks))),
            patch.object(main, "stream_chat", return_value=nullcontext(["Chat reply."])) as chat,
            patch.object(web_search.settings, "get", side_effect=_settings(backend="ddgs")),
            patch.object(web_search, "monotonic", return_value=10) as clock,
            patch.object(web_search, "_ddgs_answer",
                         return_value=("Grounded answer.", ("https://example.org/",))) as ddgs,
        ):
            main.conversation(Mock(), 5, search=search)
            clock.return_value = 40
            main.conversation(Mock(), 5, search=search)
            clock.return_value = 131
            main.conversation(Mock(), 5, search=search)

        self.assertEqual([call.args[0] for call in ddgs.call_args_list], [
            subject, f"{subject}: {question.removeprefix('Do you know ')}",
        ])
        chat.assert_called_once_with(question)


def _settings(*, backend="auto", api="local", endpoint="http://127.0.0.1:8080/v1", engine="google"):
    values = {
        ("web_search", "enabled"): "true", ("web_search", "backend"): backend,
        ("web_search", "browser_engine"): engine, ("tools", "mode"): "auto",
        ("llm", "backend"): api, ("llm", "base_url"): endpoint, ("llm", "api_key"): "synthetic-key",
    }
    return lambda section, key: values[section, key]
