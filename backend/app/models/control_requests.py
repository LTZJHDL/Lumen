from typing import Annotated, List, Literal, Union

from pydantic import BaseModel, Field, TypeAdapter


class SplitSubtask(BaseModel):
    core_task_definition: str
    detail_task_description: str


class MergeTaskDefinition(BaseModel):
    core_task_definition: str
    detail_task_description: str


class SplitRequest(BaseModel):
    type: Literal['SPLIT']
    target_token_id: str
    reason: str
    subtasks: List[SplitSubtask]


class MergeRequest(BaseModel):
    type: Literal['MERGE']
    source_token_ids: List[str]
    reason: str
    merged_task: MergeTaskDefinition


class RevertRequest(BaseModel):
    type: Literal['REVERT']
    target_token_id: str
    target_commit_id: str
    reason: str


class CherryPickRequest(BaseModel):
    type: Literal['CHERRY_PICK']
    source_token_id: str
    source_commit_id: str
    target_token_id: str
    reason: str


class NeedMoreInfoRequest(BaseModel):
    type: Literal['NEED_MORE_INFO']
    target_token_id: str
    reason: str
    missing_info: str


ControlRequest = Annotated[
    Union[
        SplitRequest,
        MergeRequest,
        RevertRequest,
        CherryPickRequest,
        NeedMoreInfoRequest,
    ],
    Field(discriminator='type'),
]

control_request_adapter = TypeAdapter(ControlRequest)
control_request_list_adapter = TypeAdapter(List[ControlRequest])
