output "server_ip" {
  description = "Public IP of the bot server"
  value       = digitalocean_droplet.bot_server.ipv4_address
}

output "bot_url" {
  description = "HTTPS URL for the bot"
  value       = "https://${var.bot_domain}"
}
