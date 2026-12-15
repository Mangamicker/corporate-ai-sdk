terraform {
  backend "s3" {
    key          = "sdk/terraform.tfstate"
    region       = "us-east-2"
    use_lockfile = true
    encrypt      = true
  }
}
