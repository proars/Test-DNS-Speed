# Configuration Guide

## Overview

The DNS Speed Test Tool uses `config.json` for flexible configuration of DNS resolvers, test domains, and settings.

## Quick Start

1. Copy the example configuration:
   ```bash
   copy config.example.json config.json
   ```
   (On Linux/Mac: `cp config.example.json config.json`)

2. Edit `config.json` with your preferred settings

3. Run the tool:
   ```bash
   python main.py
   ```

## Configuration Structure

### DNS Resolvers

Add or modify DNS servers in the `dns_resolvers` array:

```json
{
  "dns_resolvers": [
    {
      "ip": "8.8.8.8",
      "description": "Google Public DNS",
      "enabled": true
    }
  ]
}
```

**Fields:**
- `ip` (required): Valid IPv4 or IPv6 address
- `description` (required): Friendly name for the resolver
- `enabled` (optional): Set to `false` to temporarily disable without removing

### Test Domains

Customize which domains to test:

```json
{
  "test_domains": [
    "google.com",
    "github.com",
    "your-site.com"
  ]
}
```

**Tips:**
- Use domains relevant to your use case
- More domains = longer test time but more accurate results
- Mix of popular and niche domains recommended

### Settings

Fine-tune testing behavior:

```json
{
  "settings": {
    "timeout": 1.0,
    "max_retries": 1,
    "max_workers": 10,
    "max_consecutive_failures": 3,
    "min_success_rate": 0.5,
    "quick_fail_threshold": 3
  }
}
```

**Parameters:**

| Setting | Type | Default | Description |
|---------|------|---------|-------------|
| `timeout` | float | 1.0 | DNS query timeout in seconds |
| `max_retries` | int | 1 | Number of retry attempts per query |
| `max_workers` | int | 10 | Parallel workers for testing |
| `max_consecutive_failures` | int | 3 | Failures before dropping resolver |
| `min_success_rate` | float | 0.5 | Success rate (0.0-1.0) below which a resolver is flagged ⚠ in the output; display only, doesn't affect dropping |
| `quick_fail_threshold` | int | 3 | Consecutive timeouts before skipping remaining domains |

**Notes:**

- `max_retries` applies to timeouts and other errors (e.g. server refusal / SERVFAIL) but not to NXDOMAIN or NoAnswer, which fail immediately. Each query is attempted at most `max_retries` + 1 times.
- `quick_fail_threshold` counts consecutive query timeouts only; any non-timeout result resets the counter. Once reached, the remaining domains for that resolver are skipped and counted as failures.

## Common Configurations

### Fast Testing (Quick Results)

```json
{
  "test_domains": ["google.com", "github.com", "amazon.com"],
  "settings": {
    "timeout": 0.5,
    "max_workers": 15,
    "quick_fail_threshold": 2
  }
}
```

### Thorough Testing (Maximum Accuracy)

```json
{
  "settings": {
    "timeout": 3.0,
    "max_retries": 3,
    "max_workers": 5,
    "quick_fail_threshold": 5
  }
}
```

### Slow Network Configuration

```json
{
  "settings": {
    "timeout": 5.0,
    "max_retries": 2,
    "max_workers": 3,
    "quick_fail_threshold": 5
  }
}
```

## Adding Popular DNS Servers

### Public DNS Providers

```json
{
  "dns_resolvers": [
    {"ip": "8.8.8.8", "description": "Google Primary", "enabled": true},
    {"ip": "8.8.4.4", "description": "Google Secondary", "enabled": true},
    {"ip": "1.1.1.1", "description": "Cloudflare Primary", "enabled": true},
    {"ip": "1.0.0.1", "description": "Cloudflare Secondary", "enabled": true},
    {"ip": "9.9.9.9", "description": "Quad9 Primary", "enabled": true},
    {"ip": "149.112.112.112", "description": "Quad9 Secondary", "enabled": true},
    {"ip": "208.67.222.222", "description": "OpenDNS Primary", "enabled": true},
    {"ip": "208.67.220.220", "description": "OpenDNS Secondary", "enabled": true}
  ]
}
```

### Privacy-Focused DNS

```json
{
  "dns_resolvers": [
    {"ip": "9.9.9.9", "description": "Quad9 (Privacy)", "enabled": true},
    {"ip": "1.1.1.1", "description": "Cloudflare (Privacy)", "enabled": true},
    {"ip": "94.140.14.14", "description": "AdGuard DNS", "enabled": true}
  ]
}
```

### Local/Custom DNS

```json
{
  "dns_resolvers": [
    {"ip": "192.168.1.1", "description": "Router DNS", "enabled": true},
    {"ip": "10.0.0.1", "description": "Local DNS Server", "enabled": true},
    {"ip": "your.dns.ip.here", "description": "Custom DNS", "enabled": true}
  ]
}
```

## Command Line Overrides

Command-line arguments take precedence over `config.json`:

```bash
# Override timeout and workers
python main.py --timeout 2.0 --workers 20

# Use different config file
python main.py --config my-custom-config.json

# Override multiple settings
python main.py --timeout 1.5 --retries 2 --max-failures 5
```

`--no-history` skips writing `dns_test_history.json` and `dns_stats.json` and also skips chart generation. Without it, Ctrl+C saves partial results (failure history and statistics for resolvers that finished).

## IP Address Validation

The tool automatically validates IP addresses:

✅ **Valid:**
- `8.8.8.8` (IPv4)
- `2001:4860:4860::8888` (IPv6)

❌ **Invalid:**
- `xxx.xxx.xxx.xxx` (placeholder)
- `256.1.1.1` (out of range)
- `invalid-address` (not an IP)

Invalid addresses are logged and skipped automatically.

## Troubleshooting

### Config file not loading

**Issue:** "Config file config.json not found"

**Solution:** 
1. Create `config.json` from `config.example.json`
2. Or let the tool use default values automatically

### Invalid JSON syntax

**Issue:** "Error parsing config file"

**Solution:**
1. Check JSON syntax (commas, brackets, quotes)
2. Use a JSON validator: https://jsonlint.com
3. Restore from `config.example.json` if needed

### All resolvers disabled

**Issue:** "No valid DNS resolvers found"

**Solution:**
- Ensure at least one resolver has `"enabled": true`
- Check IP addresses are valid
- Verify JSON structure is correct

## Best Practices

1. **Start with defaults**: Use provided configuration as template
2. **Test incrementally**: Enable few resolvers first, then add more
3. **Adjust for network**: Increase timeout on slow connections
4. **Balance workers**: More isn't always better (10-15 is optimal)
5. **Use comments**: Add `_comment` fields for documentation
6. **Keep backups**: Save working configurations
7. **Version control**: Track config changes in git

## Files Generated

The tool creates these files:

- `config.json` - Your configuration (you create this)
- `dns_test_history.json` - Consecutive-failure tracking used to drop resolvers (auto-created)
- `dns_test.log` - Detailed logs (auto-created)
- `dns_stats.json` - Per-run statistics, last 100 runs (auto-created)
- `charts/` - Comparison chart, `dns_comparison_latest.png` (auto-created, overwritten each run)

Don't manually edit history/log files - they're managed automatically.

## Advanced Tips

### Environment-Specific Configs

Create multiple configuration files:

```bash
python main.py --config config-home.json
python main.py --config config-office.json
python main.py --config config-datacenter.json
```

### Automated Testing

Use in scripts:

```bash
#!/bin/bash
python main.py --config config.json --timeout 2.0 > results.txt
```

### Performance Monitoring

Run periodically to build per-run statistics in `dns_stats.json` (last 100 runs); each run also regenerates the comparison chart:

```bash
# Windows Task Scheduler / Linux cron
0 */6 * * * python /path/to/main.py
```

## Support

For issues or questions:
1. Check this guide
2. Review example configuration
3. Check logs in `dns_test.log`
4. Verify network connectivity
5. Open an issue on GitHub
