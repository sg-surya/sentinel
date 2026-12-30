"""Conservative project profiling. Cues are not a claim of absence."""
def profile(inventory):
    integrations=inventory.get('integration_details',[])
    categories={x.get('category') for x in integrations}
    names={x.get('name') for x in integrations}
    exts=inventory.get('source_extensions',{})
    web=bool(exts.get('.html') or categories.intersection({'frontend','routing','framework','build'}) or
             any(exts.get(x) for x in ('.jsx','.tsx','.vue','.svelte')))
    database=bool(inventory.get('entity_candidates') or inventory.get('policy_candidates') or
                  inventory.get('index_candidates') or categories.intersection({'database','backend-service'}) or
                  exts.get('.sql') or exts.get('.prisma'))
    backend=bool(inventory.get('endpoint_candidates') or categories.intersection({'backend','backend-service','database'}))
    remote=bool(inventory.get('http_request_candidates') or categories.intersection({'http','ai','payments','backend-service'}))
    if web and backend: kind='Full-stack candidate'
    elif web and remote: kind='Frontend with external services candidate'
    elif web: kind='Frontend candidate'
    elif backend: kind='Backend candidate'
    else: kind='Unclassified project'
    signals=[]
    if names: signals.append('Detected technologies: '+', '.join(sorted(names)))
    if inventory.get('endpoint_candidates'): signals.append('Server endpoint candidates present')
    if database: signals.append('Data store, schema, policy or backend-service indicators present')
    if remote: signals.append('External request or integration indicators present')
    if not signals: signals.append('Insufficient recognized framework signals')
    return {'project_type':kind, 'database_indicators':database,
            'database_recommendation':'REVIEW' if database or not web or backend or remote else 'CONFIRM_ABSENCE',
            'web_indicators':web,'backend_indicators':backend,'external_service_indicators':remote,
            'signals':signals,'limitations':'Heuristic proposal only; reconcile actual application architecture before marking any domain out of scope.'}
