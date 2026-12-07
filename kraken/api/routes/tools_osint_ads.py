"""
Google Ads Transparency OSINT Tools for Kraken AI

This module provides tools for investigating scam advertisers through
Google's Ads Transparency Center API.

USAGE INSTRUCTIONS FOR AI INSTANCES:
=====================================

1. BROWSER-BASED EXTRACTION (Primary Method):
   - Navigate to https://adstransparency.google.com in Chrome/Firefox
   - Open DevTools Console (F12 -> Console)
   - Use the JavaScript extractor stored at /api/osint/ads/extractor-script
   - The script queries Google's internal SearchCreatives API
   - Results are stored in window.SCAM_REPORT

2. AUTOMATED ANALYSIS:
   - POST domains to /api/osint/ads/analyze with a list of domains
   - The tool will generate investigation reports
   - Cross-reference with WHOIS, DNS, and certificate transparency

3. REPORT INGESTION:
   - POST the JSON report from browser extraction to /api/osint/ads/ingest
   - This stores the data for correlation with other OSINT sources

KEY DATA POINTS EXTRACTED:
- Advertiser ID (Google internal)
- Obfuscated Customer ID (Google Ads account identifier)
- Ad Group IDs
- Creative IDs
- Preview URLs
- Proof URLs (direct links to ad transparency pages)

INVESTIGATION WORKFLOW:
1. Collect suspicious domains
2. Run browser extraction script
3. Ingest report into Kraken
4. Cross-reference advertisers across domains
5. Generate takedown report with evidence
"""

import logging
import json
import re
from datetime import datetime
from typing import Dict, Any, List, Optional
from flask import Blueprint, request, jsonify

logger = logging.getLogger(__name__)

# Blueprint for OSINT Ads routes
osint_ads_bp = Blueprint('osint_ads', __name__, url_prefix='/api/osint/ads')

# In-memory storage for ad reports (in production, use database)
_ad_reports = []
_advertiser_db = {}

# The JavaScript extractor script
BROWSER_EXTRACTOR_SCRIPT = '''
/**
 * Google Ads Transparency Center - Scam Domain Investigator
 * 
 * USAGE:
 * 1. Go to https://adstransparency.google.com
 * 2. Open DevTools Console (F12 -> Console)
 * 3. Paste this entire script and press Enter
 * 4. Wait for scan to complete
 * 5. Copy results: copy(JSON.stringify(window.SCAM_REPORT, null, 2))
 * 
 * CUSTOMIZATION:
 * - Edit the 'domains' array to add your target domains
 * - Change region code in proof_url (default: MD for Moldova)
 */

(async function extractFullAdsReport() {
    // ========== EDIT DOMAINS HERE ==========
    const domains = [
        // Add your suspicious domains here
        "example-scam.com",
        "fake-recovery.com"
    ];
    // =======================================

    const xsrfToken = window.$acx?.xsrfToken || '';
    const allAds = [];
    const creativeImages = [];

    console.log('🔍 SCANNING ' + domains.length + ' DOMAINS...\\n');

    for (const domain of domains) {
        const payload = {
            "2": 100,  // Max results
            "3": {"8": [2498], "12": {"1": domain, "2": true}},
            "7": {"1": 1, "2": 0, "3": 2498}
        };

        try {
            const response = await fetch('/anji/_/rpc/SearchService/SearchCreatives?authuser=0', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/x-www-form-urlencoded',
                    'x-same-domain': '1',
                    'x-framework-xsrf-token': xsrfToken
                },
                body: 'f.req=' + encodeURIComponent(JSON.stringify(payload))
            });

            const data = await response.json();
            const ads = data["1"] || [];
            console.log(`📊 ${domain}: ${ads.length} ads found`);

            ads.forEach(ad => {
                const previewUrl = ad["3"]?.["1"]?.["4"] || '';
                let customerId = '', creativeIdNum = '', adGroupId = '';

                // Extract Google Ads identifiers from preview URL
                if (previewUrl.includes('obfuscatedCustomerId=')) {
                    customerId = previewUrl.split('obfuscatedCustomerId=')[1].split('&')[0];
                }
                if (previewUrl.includes('creativeId=')) {
                    creativeIdNum = previewUrl.split('creativeId=')[1].split('&')[0];
                }
                if (previewUrl.includes('adGroupId=')) {
                    adGroupId = previewUrl.split('adGroupId=')[1].split('&')[0];
                }

                const adData = {
                    domain: domain,
                    advertiser: ad["12"],
                    advertiser_id: ad["1"],
                    creative_id: ad["2"],
                    google_customer_id: customerId,
                    google_creative_id: creativeIdNum,
                    google_adgroup_id: adGroupId,
                    platforms_shown: ad["13"],
                    preview_url: previewUrl,
                    proof_url: `https://adstransparency.google.com/advertiser/${ad["1"]}/creative/${ad["2"]}?region=MD`
                };

                allAds.push(adData);

                if (previewUrl) {
                    creativeImages.push({
                        advertiser: ad["12"],
                        domain: domain,
                        creative_id: ad["2"],
                        preview_url: previewUrl,
                        proof_url: adData.proof_url
                    });
                }
            });
        } catch(e) {
            console.error(`❌ Error for ${domain}: ${e.message}`);
        }

        await new Promise(r => setTimeout(r, 300));  // Rate limiting
    }

    // Build advertiser summary
    const advertisers = {};
    allAds.forEach(ad => {
        if (!advertisers[ad.advertiser]) {
            advertisers[ad.advertiser] = {
                id: ad.advertiser_id,
                customer_ids: new Set(),
                adgroup_ids: new Set(),
                total_ads: 0,
                domains: new Set(),
                creatives: []
            };
        }
        advertisers[ad.advertiser].total_ads++;
        advertisers[ad.advertiser].domains.add(ad.domain);
        if (ad.google_customer_id) {
            advertisers[ad.advertiser].customer_ids.add(ad.google_customer_id);
        }
        if (ad.google_adgroup_id) {
            advertisers[ad.advertiser].adgroup_ids.add(ad.google_adgroup_id);
        }
        advertisers[ad.advertiser].creatives.push({
            creative_id: ad.creative_id,
            google_creative_id: ad.google_creative_id,
            domain: ad.domain,
            proof_url: ad.proof_url,
            preview_url: ad.preview_url
        });
    });

    // Convert Sets to Arrays for JSON serialization
    const report = {
        scan_date: new Date().toISOString(),
        scan_source: "Google Ads Transparency Center",
        total_ads: allAds.length,
        total_advertisers: Object.keys(advertisers).length,
        total_domains_scanned: domains.length,
        domains_scanned: domains,
        advertisers: Object.fromEntries(
            Object.entries(advertisers).map(([name, data]) => [
                name,
                {
                    ...data,
                    customer_ids: [...data.customer_ids],
                    adgroup_ids: [...data.adgroup_ids],
                    domains: [...data.domains]
                }
            ])
        ),
        all_ads: allAds,
        creative_previews: creativeImages
    };

    // Print summary
    console.log('\\n' + '═'.repeat(70));
    console.log('📋 SCAM ADVERTISER INTELLIGENCE REPORT');
    console.log('═'.repeat(70));
    console.log(`📅 Scan Date: ${report.scan_date}`);
    console.log(`🌐 Domains Scanned: ${domains.length}`);
    console.log(`📢 Total Ads Found: ${allAds.length}`);
    console.log(`👤 Total Advertisers: ${Object.keys(advertisers).length}`);

    Object.entries(advertisers).forEach(([name, data]) => {
        console.log(`\\n🏢 ${name}`);
        console.log(`   Advertiser ID: ${data.id}`);
        console.log(`   Google Ads Customer IDs: ${[...data.customer_ids].join(', ') || 'N/A'}`);
        console.log(`   Total Ads: ${data.total_ads}`);
        console.log(`   Domains: ${[...data.domains].join(', ')}`);
        console.log(`   Profile: https://adstransparency.google.com/advertiser/${data.id}`);
    });

    // Store in window for easy access
    window.SCAM_REPORT = report;
    console.log('\\n✅ Full report stored in window.SCAM_REPORT');
    console.log('📋 To copy: copy(JSON.stringify(window.SCAM_REPORT, null, 2))');

    return report;
})();
'''


@osint_ads_bp.route('/extractor-script', methods=['GET'])
def get_extractor_script():
    """
    Get the JavaScript extractor script for browser-based extraction.
    
    Usage:
        1. GET this endpoint to retrieve the script
        2. Modify the domains array in the script
        3. Run in browser console at adstransparency.google.com
    """
    try:
        # Get custom domains from query params if provided
        domains = request.args.getlist('domains')
    
        script = BROWSER_EXTRACTOR_SCRIPT
    
        if domains:
            # Replace the placeholder domains with provided ones
            domain_array = json.dumps(domains, indent=8)
            script = re.sub(
                r'const domains = \[.*?\];',
                f'const domains = {domain_array};',
                script,
                flags=re.DOTALL
            )
    
        return jsonify({
            "success": True,
            "description": "JavaScript extractor for Google Ads Transparency Center",
            "usage": [
                "1. Go to https://adstransparency.google.com",
                "2. Open DevTools Console (F12 -> Console)",
                "3. Paste the script below and press Enter",
                "4. Wait for scan to complete",
                "5. Copy results: copy(JSON.stringify(window.SCAM_REPORT, null, 2))",
                "6. POST the JSON to /api/osint/ads/ingest"
            ],
            "script": script,
            "domains_included": domains if domains else ["example-scam.com", "fake-recovery.com"]
        })


    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@osint_ads_bp.route('/ingest', methods=['POST'])
def ingest_report():
    """
    Ingest a scam report from browser extraction.
    
    Expected JSON body: The window.SCAM_REPORT object from browser extraction
    """
    try:
        report = request.get_json()
        
        if not report:
            return jsonify({"success": False, "error": "No JSON body provided"}), 400
        
        # Validate required fields
        required = ['scan_date', 'advertisers', 'all_ads']
        missing = [f for f in required if f not in report]
        if missing:
            return jsonify({
                "success": False, 
                "error": f"Missing required fields: {missing}"
            }), 400
        
        # Add ingestion metadata
        report['ingested_at'] = datetime.utcnow().isoformat()
        report['report_id'] = f"ADS-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"
        
        # Store report
        _ad_reports.append(report)
        
        # Update advertiser database
        for name, data in report.get('advertisers', {}).items():
            if name not in _advertiser_db:
                _advertiser_db[name] = {
                    'first_seen': report['scan_date'],
                    'advertiser_id': data.get('id'),
                    'customer_ids': set(),
                    'domains': set(),
                    'total_ads_seen': 0,
                    'reports': []
                }
            
            _advertiser_db[name]['customer_ids'].update(data.get('customer_ids', []))
            _advertiser_db[name]['domains'].update(data.get('domains', []))
            _advertiser_db[name]['total_ads_seen'] += data.get('total_ads', 0)
            _advertiser_db[name]['reports'].append(report['report_id'])
            _advertiser_db[name]['last_seen'] = report['scan_date']
        
        logger.info(f"📊 Ingested ads report: {report['report_id']} - {len(report.get('all_ads', []))} ads from {len(report.get('advertisers', {}))} advertisers")
        
        return jsonify({
            "success": True,
            "report_id": report['report_id'],
            "stats": {
                "ads_ingested": len(report.get('all_ads', [])),
                "advertisers_tracked": len(report.get('advertisers', {})),
                "domains_covered": len(report.get('domains_scanned', []))
            },
            "message": "Report ingested successfully"
        })
        
    except Exception as e:
        logger.error(f"Failed to ingest ads report: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@osint_ads_bp.route('/advertisers', methods=['GET'])
def list_advertisers():
    """List all tracked advertisers from ingested reports."""
    try:
        # Convert sets to lists for JSON serialization
        advertisers = {}
        for name, data in _advertiser_db.items():
            advertisers[name] = {
                **data,
                'customer_ids': list(data['customer_ids']),
                'domains': list(data['domains'])
            }
        
        return jsonify({
            "success": True,
            "total_advertisers": len(advertisers),
            "advertisers": advertisers
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@osint_ads_bp.route('/reports', methods=['GET'])
def list_reports():
    """List all ingested reports."""
    try:
        summaries = []
        for report in _ad_reports:
            summaries.append({
                "report_id": report.get('report_id'),
                "scan_date": report.get('scan_date'),
                "ingested_at": report.get('ingested_at'),
                "total_ads": report.get('total_ads'),
                "total_advertisers": report.get('total_advertisers'),
                "domains_scanned": report.get('domains_scanned', [])
            })
        
        return jsonify({
            "success": True,
            "total_reports": len(summaries),
            "reports": summaries
        })
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500


@osint_ads_bp.route('/search', methods=['GET'])
def search_ads():
    """
    Search across all ingested ads data.
    
    Query params:
        - domain: Search by domain
        - advertiser: Search by advertiser name
        - customer_id: Search by Google Ads customer ID
    """
    try:
        domain = request.args.get('domain', '').lower()
        advertiser = request.args.get('advertiser', '').lower()
        customer_id = request.args.get('customer_id', '')
    
        results = []
    
        for report in _ad_reports:
            for ad in report.get('all_ads', []):
                match = True
            
                if domain and domain not in ad.get('domain', '').lower():
                    match = False
                if advertiser and advertiser not in ad.get('advertiser', '').lower():
                    match = False
                if customer_id and customer_id != ad.get('google_customer_id', ''):
                    match = False
            
                if match:
                    results.append({
                        **ad,
                        'report_id': report.get('report_id'),
                        'scan_date': report.get('scan_date')
                    })
    
        return jsonify({
            "success": True,
            "total_results": len(results),
            "query": {
                "domain": domain or None,
                "advertiser": advertiser or None,
                "customer_id": customer_id or None
            },
            "results": results
        })


    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@osint_ads_bp.route('/generate-takedown', methods=['POST'])
def generate_takedown_report():
    """
    Generate a takedown report for submission to Google.
    
    Request body:
        - advertiser_ids: List of advertiser IDs to include
        - include_evidence: Boolean, include proof URLs
    """
    try:
        data = request.get_json() or {}
        advertiser_ids = data.get('advertiser_ids', [])
        include_evidence = data.get('include_evidence', True)
        
        if not advertiser_ids and not _advertiser_db:
            return jsonify({
                "success": False,
                "error": "No advertisers specified and no data ingested"
            }), 400
        
        # If no specific IDs, use all
        if not advertiser_ids:
            target_advertisers = _advertiser_db
        else:
            target_advertisers = {
                name: data for name, data in _advertiser_db.items()
                if data.get('advertiser_id') in advertiser_ids
            }
        
        # Build takedown report
        report_lines = [
            "=" * 70,
            "GOOGLE ADS POLICY VIOLATION REPORT",
            "Generated by Kraken AI OSINT Tools",
            f"Date: {datetime.utcnow().isoformat()}",
            "=" * 70,
            "",
            "SUMMARY OF VIOLATIONS:",
            f"- Total Fraudulent Advertisers: {len(target_advertisers)}",
            f"- Total Scam Domains Promoted: {sum(len(d.get('domains', [])) for d in target_advertisers.values())}",
            "",
            "ADVERTISER DETAILS:",
            "-" * 70,
        ]
        
        evidence_urls = []
        
        for name, data in target_advertisers.items():
            domains = list(data.get('domains', []))
            customer_ids = list(data.get('customer_ids', []))
            
            report_lines.extend([
                f"\nAdvertiser: {name}",
                f"  Advertiser ID: {data.get('advertiser_id')}",
                f"  Google Ads Customer IDs: {', '.join(customer_ids) if customer_ids else 'N/A'}",
                f"  Fraudulent Domains: {', '.join(domains)}",
                f"  Total Ads: {data.get('total_ads_seen', 'Unknown')}",
                f"  First Seen: {data.get('first_seen', 'Unknown')}",
                f"  Last Seen: {data.get('last_seen', 'Unknown')}",
                f"  Transparency URL: https://adstransparency.google.com/advertiser/{data.get('advertiser_id')}",
            ])
            
            if include_evidence:
                evidence_urls.append({
                    "advertiser": name,
                    "transparency_url": f"https://adstransparency.google.com/advertiser/{data.get('advertiser_id')}",
                    "domains": domains
                })
        
        report_lines.extend([
            "",
            "-" * 70,
            "RECOMMENDED ACTIONS:",
            "1. Suspend all listed Google Ads customer accounts",
            "2. Remove all active ads promoting the listed domains",
            "3. Add domains to Google Safe Browsing blocklist",
            "4. Investigate advertiser payment methods for fraud patterns",
            "",
            "=" * 70,
        ])
        
        report_text = "\n".join(report_lines)
        
        return jsonify({
            "success": True,
            "report_text": report_text,
            "evidence_urls": evidence_urls if include_evidence else [],
            "advertisers_included": len(target_advertisers),
            "generated_at": datetime.utcnow().isoformat()
        })
        
    except Exception as e:
        logger.error(f"Failed to generate takedown report: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@osint_ads_bp.route('/help', methods=['GET'])
def get_help():
    """Get comprehensive help for using the Google Ads OSINT tools."""
    try:
        return jsonify({
            "success": True,
            "tool_name": "Google Ads Transparency OSINT",
            "description": "Tools for investigating scam advertisers through Google's Ads Transparency Center",
            "workflow": {
                "step_1": {
                    "name": "Get Extractor Script",
                    "endpoint": "GET /api/osint/ads/extractor-script",
                    "description": "Retrieve the JavaScript extractor. Optionally pass ?domains=domain1.com&domains=domain2.com"
                },
                "step_2": {
                    "name": "Run in Browser",
                    "description": "Navigate to https://adstransparency.google.com, open DevTools Console, paste script"
                },
                "step_3": {
                    "name": "Copy Results",
                    "description": "After scan completes, run: copy(JSON.stringify(window.SCAM_REPORT, null, 2))"
                },
                "step_4": {
                    "name": "Ingest Report",
                    "endpoint": "POST /api/osint/ads/ingest",
                    "description": "POST the JSON report to store and analyze"
                },
                "step_5": {
                    "name": "Analyze & Search",
                    "endpoints": [
                        "GET /api/osint/ads/advertisers - List all tracked advertisers",
                        "GET /api/osint/ads/search?domain=X - Search by domain",
                        "GET /api/osint/ads/reports - List all reports"
                    ]
                },
                "step_6": {
                    "name": "Generate Takedown",
                    "endpoint": "POST /api/osint/ads/generate-takedown",
                    "description": "Generate a formatted takedown report for Google"
                }
            },
            "api_data_structure": {
                "ad_record": {
                    "domain": "The scam domain being advertised",
                    "advertiser": "Advertiser display name",
                    "advertiser_id": "Google internal advertiser ID",
                    "google_customer_id": "Obfuscated Google Ads customer ID",
                    "google_adgroup_id": "Ad group identifier",
                    "creative_id": "Creative identifier",
                    "preview_url": "URL to preview the ad creative",
                    "proof_url": "Direct link to ads transparency page (evidence)"
                }
            },
            "notes": [
                "The browser script must be run on adstransparency.google.com due to CORS",
                "Rate limiting is built into the script (300ms between requests)",
                "Reports are stored in memory - restart clears data",
                "For production, integrate with database storage"
            ]
        })


    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

def register_osint_ads_routes(app):
    """Register the OSINT Ads blueprint with the Flask app."""
    app.register_blueprint(osint_ads_bp)
    logger.info("✅ OSINT Ads Transparency routes registered")
