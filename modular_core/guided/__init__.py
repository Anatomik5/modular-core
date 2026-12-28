"""Optional composition. Existing pipelines, providers and prompts stay unchanged."""

from ..core.exchange import question
from ..pipeline import Pipeline, Request, SYSTEM
from .arguments import ArgumentExtractor, SOLVERS
from .router import SemanticRouter
from .verifier import AnswerVerifier

__all__ = ["GuidedPipeline", "SemanticRouter", "ArgumentExtractor", "AnswerVerifier"]


class GuidedPipeline(Pipeline):
    """Route and bind once per request. The host installs other providers via hub."""

    def __init__(
        self,
        models=None,
        *,
        planner=None,
        tools=True,
        specialists=None,
        router=SemanticRouter(),
        extractor=ArgumentExtractor(),
        verifier=AnswerVerifier(),
    ):
        super().__init__(models, planner=planner, tools=tools)
        self.specialists = dict(SOLVERS if specialists is None else specialists)
        self.router = router
        self.extractor = extractor
        self.verifier = verifier

    def inspect(self, text: str) -> Request:
        # Per-request registrations avoid mutating state shared by concurrent callers.
        question(text)
        app = Pipeline(self.models, planner=self.planner, tools=self.tools)
        route = self.router.route(text) if self.router else None
        args = None
        if self.router is None:
            for name, solve in self.specialists.items():
                app.hub.mount(name, solve)
        elif route in self.specialists:
            args = self.extractor.extract(text, route) if self.extractor else text
            if args:
                solve = self.specialists[route]
                app.hub.mount(route, lambda _: solve(args))
        app.hub.extend(self.hub)
        req = app.inspect(text)
        info = dict(route=route, arguments=args)
        return Request(req.packet, req.prompt, {**req.decision, "guidance": info})

    def verify(self, request: Request, raw_text: str) -> dict:
        if self.verifier is None:
            return dict(text=raw_text, status="abstain", reason="disabled")
        return self.verifier.verify(request, raw_text)

    def answer(self, text: str, writer: str = "writer") -> dict:
        if self.models is None:
            raise RuntimeError("A local writer is required for generation")
        request = self.inspect(text)
        response = self.models.complete(writer, SYSTEM, request.prompt, max_tokens=96)
        verdict = self.verify(request, response["text"])
        return dict(
            response,
            raw_text=response["text"],
            text=verdict["text"],
            verification=dict(status=verdict["status"], reason=verdict["reason"]),
        )
