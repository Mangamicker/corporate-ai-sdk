output "dev_publisher_role_arn" {
  description = "ARN of corporate-ai-sdk-dev-publisher, piped into the AWS_DEV_PUBLISHER_ROLE_ARN repository secret. Holds the account ID."
  value       = aws_iam_role.publisher["dev"].arn
  sensitive   = true
}

output "release_publisher_role_arn" {
  description = "ARN of corporate-ai-sdk-release-publisher, piped into the AWS_RELEASE_PUBLISHER_ROLE_ARN repository secret. Holds the account ID."
  value       = aws_iam_role.publisher["release"].arn
  sensitive   = true
}
