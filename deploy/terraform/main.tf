resource "digitalocean_droplet" "bot_server" {
  name     = "tezemojibot-prod"
  size     = var.droplet_size
  image    = "ubuntu-22-04-x64"
  region   = var.region
  ssh_keys = [var.ssh_fingerprint]
  tags     = ["tezemojibot", "production"]
}

resource "digitalocean_firewall" "bot_firewall" {
  name        = "tezemojibot-fw"
  droplet_ids = [digitalocean_droplet.bot_server.id]

  inbound_rule {
    protocol         = "tcp"
    port_range       = "22"
    source_addresses = [var.ops_cidr]
  }

  inbound_rule {
    protocol         = "tcp"
    port_range       = "80"
    source_addresses = ["0.0.0.0/0", "::/0"]
  }

  inbound_rule {
    protocol         = "tcp"
    port_range       = "443"
    source_addresses = ["0.0.0.0/0", "::/0"]
  }

  outbound_rule {
    protocol              = "tcp"
    port_range            = "all"
    destination_addresses = ["0.0.0.0/0", "::/0"]
  }

  outbound_rule {
    protocol              = "udp"
    port_range            = "all"
    destination_addresses = ["0.0.0.0/0", "::/0"]
  }
}

resource "cloudflare_record" "bot_dns" {
  zone_id = var.cloudflare_zone_id
  name    = split(".", var.bot_domain)[0]
  type    = "A"
  value   = digitalocean_droplet.bot_server.ipv4_address
  proxied = true
  ttl     = 1
}
