
"""Contributrices : Mey Tazeghdanti, Fatma Wahabi Zahra, Donia Njeh, Emna Sassi et Sarra Rmadi."""

import strawberry
from graphql import GraphQLError
from strawberry.dataloader import DataLoader
from strawberry.types import Info
from asgiref.sync import sync_to_async

from contracts.web3_zk_client import verify_credential
from contracts.vc_credentials import (
    demo_issuer_key,
    did_key_from_public,
)

from .models import (
    ProjectSubmission,
    SkillReview,
    StakeholderUser,
    VerifiableCredential,
)


@strawberry.type
class ValidatedSkill:
    code: str
    name: str


async def load_validated_skills(
    submission_ids: list[int],
) -> list[list[ValidatedSkill]]:

    skills_by_submission: dict[int, list[ValidatedSkill]] = {
        submission_id: [] for submission_id in submission_ids
    }

    reviews = (
        SkillReview.objects
        .filter(
            submission_id__in=submission_ids,
            decision=SkillReview.Decision.APPROVED,
        )
        .values_list("submission_id", "skill__code", "skill__name")
        .order_by("skill__code")
    )

    async for submission_id, code, name in reviews:
        skills_by_submission[submission_id].append(
            ValidatedSkill(code=code, name=name)
        )

    return [
        skills_by_submission[submission_id]
        for submission_id in submission_ids
    ]


@strawberry.type
class RecruiterCredential:
    credential_id: str
    credential_hash: str
    tx_hash: str
    chain_id: int
    block_number: int
    valid: bool
    verification_reason: str


@strawberry.type
class RecruiterSubmission:
    submission_id: strawberry.Private[int]
    reference: str

    @strawberry.field
    async def validated_skills(
        self, info: Info
    ) -> list[ValidatedSkill]:

        loader = info.context.get("validated_skills_loader")

        if loader is None:
            loader = DataLoader(load_fn=load_validated_skills)
            info.context["validated_skills_loader"] = loader

        return await loader.load(self.submission_id)

    @strawberry.field
    async def credential(
        self, info: Info
    ) -> RecruiterCredential | None:

        user = info.context.get("user")

        if (
            user is None
            or not user.is_authenticated
            or user.role != StakeholderUser.Role.RECRUITER
        ):
            return None

        cert = await VerifiableCredential.objects.filter(
            submission_id=self.submission_id,
            submission__authorized_recruiters=user,
        ).afirst()

        if cert is None:
            return None

        try:
            trusted_issuers = {
                did_key_from_public(
                    demo_issuer_key().public_key()
                )
            }

            verification = await sync_to_async(
                verify_credential
            )(
                cert.vc,
                cert.contract_address,
                trusted_issuers,
            )

        except Exception:
            verification = {
                "valid": False,
                "reason": "Vérification blockchain indisponible",
            }

        return RecruiterCredential(
            credential_id=cert.credential_id,
            credential_hash=cert.credential_hash,
            tx_hash=cert.tx_hash,
            chain_id=cert.chain_id,
            block_number=cert.block_number,
            valid=verification.get("valid", False),
            verification_reason=verification.get("reason", ""),
        )


@strawberry.type
class Query:

    @strawberry.field
    async def shared_submissions(
        self, info: Info
    ) -> list[RecruiterSubmission]:

        user = info.context.get("user")

        if (
            user is None
            or not user.is_authenticated
            or user.role != StakeholderUser.Role.RECRUITER
        ):
            raise GraphQLError(
                "Cette consultation est réservée aux recruteurs."
            )

        submissions = (
            ProjectSubmission.objects
            .filter(authorized_recruiters=user)
            .values_list("pk", "reference")
            .order_by("reference")
        )

        return [
            RecruiterSubmission(
                submission_id=submission_id,
                reference=reference,
            )
            async for submission_id, reference in submissions
        ]


schema = strawberry.Schema(query=Query)
