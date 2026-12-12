from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, TypeAdapter, field_validator, model_validator

Mode = Literal["reuse","independent","challenge","alternative"]
Action = Literal["investigate","rebut","verify","logic","organize"]
Kind = Literal["question","claim","source","evidence","relation","assessment","need",
               "objection","proposal","summary","classification","framework","argument","prediction","outcome"]
Link = Literal["supports","contradicts","qualifies","depends_on","derived_from","addresses",
               "assesses","objects_to","needs","alternative","proposes","duplicate_candidate","supersedes"]
Ref = Annotated[str,Field(pattern=r"^[a-f0-9]{16}@[1-9][0-9]{0,7}$")]
Local = Annotated[str,Field(pattern=r"^\+[A-Za-z0-9_-]{1,30}$")]
NonEmpty = Annotated[str,Field(min_length=1,max_length=1200)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, strict=True)

    @field_validator("*", mode="before")
    @classmethod
    def no_null_bytes(cls, value):
        if isinstance(value,str) and "\x00" in value:
            raise ValueError("NUL 문자는 사용할 수 없습니다.")
        return value


class Scope(Strict):
    direction: Literal["both","in","out"]="both"
    links: list[Link]=Field(default_factory=list,max_length=13)
    depth: int=Field(1,ge=1,le=4)


class Start(Scope):
    include_pending: bool=False
    question: str=Field("",max_length=1200)
    root: Ref|None=None
    mode: Mode="reuse"
    action: Action="investigate"
    max_objects: int=Field(16,ge=1,le=60)
    per_link: int=Field(4,ge=1,le=12)
    budget: int=Field(12000,ge=3000,le=48000)

    @model_validator(mode="after")
    def valid_start(self):
        if not self.question and (not self.root or self.mode=="independent"):
            raise ValueError("조사할 질문을 입력하세요. 독립 연구는 중립적인 질문이 필요합니다.")
        return self


class More(Scope):
    ref: Ref


class Reason(Strict):
    reason: str=Field(min_length=5,max_length=500)


class Decision(Reason):
    action: Literal["reviewed","hidden","pending","dismiss"]


class ConnectionProposal(Reason):
    subject: Ref
    target: Ref
    link: Literal["supports","contradicts","qualifies","derived_from","addresses","alternative","duplicate_candidate"]


class Addition(Strict):
    key: Local
    kind: Kind
    title: str=Field(min_length=1,max_length=240)
    body: str=Field("",max_length=6000)
    source: Ref|Local|None=None
    url: str|None=Field(None,max_length=1500)
    locator: str|None=Field(None,max_length=400)
    target: Ref|Local|None=None
    subject: Ref|Local|None=None
    link: Link|None=None

    @model_validator(mode="after")
    def check_item(self):
        if self.url:
            url=TypeAdapter(HttpUrl).validate_python(self.url)
            if self.kind!="source" or url.username or url.password:
                raise ValueError("외부 링크는 원자료에만 장식 없는 HTTP(S) 주소로 기록하세요.")
            self.url=str(url)
        if self.kind=="source" and not (self.url or self.locator):
            raise ValueError("원자료에 URL 또는 서지 위치를 기록하세요.")
        if self.kind=="evidence" and not (self.source and self.locator and self.body):
            raise ValueError("증거에는 원자료 참조, 위치, 내용이 모두 필요합니다.")
        if self.kind=="relation" and not (self.subject and self.target and self.link):
            raise ValueError("관계에는 subject, target, link가 필요합니다.")
        if self.kind!="relation" and self.subject:
            raise ValueError("subject는 관계에만 씁니다.")
        fixed={"assessment":"assesses","objection":"objects_to","proposal":"proposes","need":"needs"}
        if self.kind in fixed:
            default=fixed[self.kind]
            allowed=(default,"qualifies") if self.kind=="objection" else (default,)
            if not self.target or (self.link and self.link not in allowed):
                raise ValueError("검증·반박·변경·필요 근거의 대상과 관계를 확인하세요.")
            self.link=self.link or default
        if self.kind=="proposal" and (self.target.startswith("+") or not self.body):
            raise ValueError("변경 제안에는 기존 대상 버전과 변경 후 본문이 필요합니다.")
        if bool(self.target)!=bool(self.link):
            raise ValueError("target과 link를 함께 입력하세요.")
        return self


class Result(Strict):
    schema_version: Literal[1]
    run: str=Field(pattern=r"^[a-f0-9]{16}$")
    method: NonEmpty
    ai: str|None=Field(None,max_length=160)
    references: list[Ref]=Field(default_factory=list,max_length=60)
    additions: list[Addition]=Field(default_factory=list,max_length=30)
    more: More|None=None

    @model_validator(mode="after")
    def valid_result(self):
        if bool(self.more)==bool(self.additions):
            raise ValueError("추가 조사 요청과 새 기여 중 한 가지만 보내세요.")
        keys={i.key for i in self.additions}
        if len(keys)!=len(self.additions):
            raise ValueError("같은 key가 두 번 쓰였습니다.")
        return self
