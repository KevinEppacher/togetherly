from collections.abc import Iterator
from typing import Annotated, Literal, Self
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, Field, StrictBool, model_validator
from sqlalchemy.orm import Session

from togetherly.models import BankAccount, BankProvider, Household, User
from togetherly.persistence import repositories as repo
from togetherly.services import management
from togetherly.services.decisions import seed

router = APIRouter(prefix="/households")


def database(request: Request) -> Iterator[Session]:
    with request.app.state.sessions.begin() as session:
        if request.method != "GET":
            repo.reserve_import_writer(session)
        yield session


Database = Annotated[Session, Depends(database, scope="function")]


def existing(household_id: UUID, session: Database) -> UUID:
    if repo.get_household(session, household_id) is None:
        raise LookupError
    return household_id


Selected = Annotated[UUID, Depends(existing)]
Name = Annotated[str, Field(min_length=1, max_length=150)]


class NewMember(BaseModel, extra="forbid"):
    display_name: Name
    preferred_locale: Literal["en", "de-AT"] = "en"


class MemberView(BaseModel):
    id: UUID
    display_name: str
    preferred_locale: str


class Setup(BaseModel, extra="forbid"):
    name: Name
    members: list[NewMember] = Field(min_length=2, max_length=2)


class HouseholdView(BaseModel):
    id: UUID
    name: str
    default_currency: str
    timezone: str


class AccountInput(BaseModel, extra="forbid"):
    display_name: Name
    owner_id: UUID
    bank_provider: BankProvider
    iban: Name | None = None
    is_active: StrictBool = True


class AccountChanges(BaseModel, extra="forbid"):
    display_name: Name | None = None
    owner_id: UUID | None = None
    bank_provider: BankProvider | None = None
    iban: Name | None = None
    is_active: StrictBool | None = None

    @model_validator(mode="after")
    def check_fields(self) -> Self:
        if not self.model_fields_set or any(
            value is None
            for key, value in self.model_dump(exclude_unset=True).items()
            if key != "iban"
        ):
            raise ValueError
        return self


class AccountView(BaseModel, from_attributes=True):
    id: UUID
    display_name: str
    owner_id: UUID
    bank_provider: BankProvider
    is_active: bool
    currency: str
    iban: str | None


class CategoryView(BaseModel):
    is_active: bool
    id: UUID
    name: str
    system_key: str | None


@router.get("", response_model=list[HouseholdView])
def households(session: Database) -> list[Household]:
    return repo.households(session)


@router.post("", response_model=HouseholdView, status_code=201)
def setup(data: Setup, session: Database) -> Household:
    household = Household(name=data.name)
    management.setup(
        session, household, [User(**member.model_dump()) for member in data.members]
    )
    seed(session, household.id)
    return household


@router.get("/{household_id}", response_model=HouseholdView)
def household(household_id: UUID, session: Database) -> Household:
    result = repo.get_household(session, household_id)
    if not result:
        raise LookupError
    return result


@router.get("/{household_id}/members", response_model=list[MemberView])
def members(selected: Selected, session: Database) -> list[User]:
    return repo.residents(session, selected)


@router.post("/{household_id}/members", response_model=MemberView, status_code=201)
def register(selected: Selected, data: NewMember, session: Database) -> User:
    member = User(**data.model_dump())
    management.register_member(session, selected, member)
    return member


@router.get("/{household_id}/categories", response_model=list[CategoryView])
def categories(selected: Selected, session: Database):
    return repo.categories(session, selected)


@router.get("/{household_id}/accounts")
def accounts(selected: Selected, session: Database) -> list[AccountView]:
    result = []
    for account in repo.accounts(session, selected):
        view = AccountView.model_validate(account)
        if account.iban:
            view.iban = "••••" + (account.iban[-4:] if len(account.iban) > 4 else "")
        result.append(view)
    return result


@router.get("/{household_id}/accounts/{account_id}", response_model=AccountView)
def account(selected: Selected, account_id: UUID, session: Database) -> BankAccount:
    result = repo.get_account(session, selected, account_id)
    if not result:
        raise LookupError
    return result


@router.post("/{household_id}/accounts", response_model=AccountView, status_code=201)
def create_account(
    selected: Selected, data: AccountInput, session: Database
) -> BankAccount:
    return management.save_account(session, selected, data.model_dump())


@router.patch("/{household_id}/accounts/{account_id}", response_model=AccountView)
def edit_account(
    selected: Selected, account_id: UUID, data: AccountChanges, session: Database
) -> BankAccount:
    return management.save_account(
        session, selected, data.model_dump(exclude_unset=True), account_id
    )
