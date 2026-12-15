# No encryption_key: AWS uses its managed key aws/codeartifact. A customer managed key would cost $1 a month.
resource "aws_codeartifact_domain" "sdk" {
  domain = "corporate-ai"

  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_codeartifact_repository" "dev" {
  repository  = "corporate-ai-sdk-dev"
  domain      = aws_codeartifact_domain.sdk.domain
  description = "Dev versions of corporate-ai-sdk, published from pushes to any branch."

  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_codeartifact_repository" "release" {
  repository  = "corporate-ai-sdk-release"
  domain      = aws_codeartifact_domain.sdk.domain
  description = "Releases of corporate-ai-sdk, published only from pushes to main."

  lifecycle {
    prevent_destroy = true
  }
}
