# Owned by corporate-ai-platform. This module only reads it.
data "aws_iam_openid_connect_provider" "github" {
  url = "https://token.actions.githubusercontent.com"
}

locals {
  # Immutable subject format: owner and repository IDs follow each name.
  github_subject_prefix = "repo:Mangamicker@102830288/corporate-ai-sdk@1495692975"

  publishers = {
    dev = {
      role_name      = "corporate-ai-sdk-dev-publisher"
      description    = "Assumed by the corporate-ai-sdk CI workflow on pushes to any branch, to publish dev versions."
      subject_test   = "StringLike"
      subject        = "${local.github_subject_prefix}:ref:refs/heads/*"
      policy_name    = "publish-dev-versions"
      repository_arn = aws_codeartifact_repository.dev.arn
    }
    release = {
      role_name      = "corporate-ai-sdk-release-publisher"
      description    = "Assumed by the corporate-ai-sdk CI workflow on pushes to main, to publish releases."
      subject_test   = "StringEquals"
      subject        = "${local.github_subject_prefix}:ref:refs/heads/main"
      policy_name    = "publish-releases"
      repository_arn = aws_codeartifact_repository.release.arn
    }
  }
}

data "aws_iam_policy_document" "publisher_trust" {
  for_each = local.publishers

  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRoleWithWebIdentity"]

    principals {
      type        = "Federated"
      identifiers = [data.aws_iam_openid_connect_provider.github.arn]
    }

    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }

    condition {
      test     = each.value.subject_test
      variable = "token.actions.githubusercontent.com:sub"
      values   = [each.value.subject]
    }
  }
}

resource "aws_iam_role" "publisher" {
  for_each = local.publishers

  name                 = each.value.role_name
  description          = each.value.description
  assume_role_policy   = data.aws_iam_policy_document.publisher_trust[each.key].json
  max_session_duration = 3600
}

data "aws_iam_policy_document" "publisher" {
  for_each = local.publishers

  statement {
    sid       = "GetRegistryToken"
    effect    = "Allow"
    actions   = ["codeartifact:GetAuthorizationToken"]
    resources = [aws_codeartifact_domain.sdk.arn]
  }

  # CodeArtifact tokens are STS bearer tokens, and GetServiceBearerToken accepts no resource other than "*".
  statement {
    sid       = "GetBearerToken"
    effect    = "Allow"
    actions   = ["sts:GetServiceBearerToken"]
    resources = ["*"]

    condition {
      test     = "StringEquals"
      variable = "sts:AWSServiceName"
      values   = ["codeartifact.amazonaws.com"]
    }
  }

  statement {
    sid       = "ReadOwnRepository"
    effect    = "Allow"
    actions   = ["codeartifact:GetRepositoryEndpoint", "codeartifact:ReadFromRepository"]
    resources = [each.value.repository_arn]
  }

  # Package ARN: package/<domain>/<repository>/pypi/<namespace>/<name>. PyPI packages have no namespace.
  statement {
    sid       = "PublishSdk"
    effect    = "Allow"
    actions   = ["codeartifact:PublishPackageVersion", "codeartifact:ListPackageVersions"]
    resources = ["${replace(each.value.repository_arn, ":repository/", ":package/")}/pypi//corporate-ai-sdk"]
  }
}

resource "aws_iam_role_policy" "publisher" {
  for_each = local.publishers

  name   = each.value.policy_name
  role   = aws_iam_role.publisher[each.key].id
  policy = data.aws_iam_policy_document.publisher[each.key].json
}
