"""
Local skill taxonomy + rapidfuzz extraction.
Replaces the AI-based JD parse call — zero tokens, zero latency.
"""
from __future__ import annotations
import re
import functools
from rapidfuzz import fuzz, process

# ── Taxonomy ────────────────────────────────────────────────────────────────
SKILLS: dict[str, list[str]] = {
    "languages": [
        "Python", "JavaScript", "TypeScript", "Go", "Golang", "Java", "C++", "C#",
        "Ruby", "Rust", "Swift", "Kotlin", "Scala", "PHP", "R", "Shell", "Bash",
        "PowerShell", "Dart", "Perl", "Julia", "Elixir", "Haskell", "Groovy",
        "SQL", "PL/SQL", "T-SQL", "COBOL", "Objective-C", "VBA", "SAS", "MATLAB",
        "Assembly", "Fortran", "Lua", "Clojure", "F#", "Erlang", "OCaml",
        "Solidity", "Kotlin Multiplatform", "CoffeeScript", "ActionScript",
    ],
    "frontend": [
        "React", "React.js", "Angular", "Vue.js", "Vue", "Svelte", "Next.js",
        "Nuxt.js", "Gatsby", "Remix", "jQuery", "Bootstrap", "Tailwind CSS",
        "Tailwind", "Material UI", "MUI", "Chakra UI", "HTMX", "Alpine.js",
        "Ember.js", "Backbone.js", "Stencil", "Lit", "Web Components", "Redux",
        "Zustand", "React Query", "TanStack Query", "Vite", "Webpack", "Rollup",
        "HTML", "CSS", "SCSS", "SASS", "Apollo Client", "Relay",
        "Three.js", "D3.js", "Chart.js", "Recharts", "Framer Motion",
        "React Router", "React Hook Form", "Zod", "tRPC",
    ],
    "backend": [
        "FastAPI", "Flask", "Django", "Express.js", "Express", "Node.js", "NestJS",
        "Laravel", "Rails", "Ruby on Rails", "ASP.NET", ".NET Core", ".NET",
        "Spring Boot", "Spring", "Gin", "Echo", "Fiber", "Actix", "Axum", "Hono",
        "Koa", "Fastify", "Tornado", "Sanic", "Falcon", "aiohttp", "Starlette",
        "Phoenix", "Play Framework", "Micronaut", "Quarkus", "Vert.x",
        "REST API", "REST", "RESTful", "gRPC", "GraphQL", "WebSocket", "MQTT",
        "AMQP", "Protobuf", "OpenAPI", "Swagger", "JSON API", "tRPC",
        "Celery", "Dramatiq", "RQ", "Bull", "BullMQ", "Sidekiq",
    ],
    "cloud_aws": [
        "AWS", "Amazon Web Services", "EC2", "S3", "Lambda", "ECS", "EKS",
        "RDS", "DynamoDB", "SQS", "SNS", "SageMaker", "Bedrock", "CloudFront",
        "Route 53", "VPC", "IAM", "CloudWatch", "Kinesis", "Glue", "Athena",
        "Redshift", "EMR", "Step Functions", "API Gateway", "Amplify", "Cognito",
        "CloudFormation", "CDK", "Elastic Beanstalk", "Lightsail", "AppSync",
        "EventBridge", "Secrets Manager", "Parameter Store", "EBS", "EFS",
        "Aurora", "ElastiCache", "OpenSearch", "MSK", "MWAA", "AWS Batch",
        "AWS CodePipeline", "AWS CodeBuild", "AWS CodeDeploy", "AWS Config",
    ],
    "cloud_azure": [
        "Azure", "Microsoft Azure", "Azure DevOps", "Azure Functions",
        "Azure Blob Storage", "AKS", "CosmosDB", "Azure SQL", "Azure AD",
        "Power BI", "Azure OpenAI", "Azure Data Factory", "Azure Databricks",
        "Azure Service Bus", "Azure Event Hub", "Azure Container Apps",
        "Azure Monitor", "Azure Key Vault", "Logic Apps", "ARM Templates",
        "Azure Pipelines", "Azure Container Registry", "Azure App Service",
    ],
    "cloud_gcp": [
        "GCP", "Google Cloud", "BigQuery", "Cloud Run", "GKE", "Cloud Functions",
        "Pub/Sub", "Dataflow", "Vertex AI", "Cloud Storage", "Spanner",
        "Firestore", "Cloud SQL", "Dataproc", "Cloud Composer", "Cloud Build",
        "Artifact Registry", "Cloud Armor", "Cloud CDN", "AlloyDB", "Cloud Tasks",
    ],
    "containers_infra": [
        "Docker", "Kubernetes", "K8s", "Helm", "Istio", "Linkerd", "ArgoCD",
        "Flux", "Terraform", "Ansible", "Pulumi", "Chef", "Puppet", "Salt",
        "Vagrant", "Packer", "Consul", "Vault", "Nomad", "Rancher",
        "Docker Compose", "Podman", "containerd", "OCI", "Service Mesh",
        "OpenShift", "Cilium", "Calico", "Envoy", "Traefik", "HAProxy",
        "HashiCorp", "Crossplane", "Kustomize", "Skaffold", "Tilt",
    ],
    "cicd": [
        "GitHub Actions", "Jenkins", "GitLab CI", "CircleCI", "Travis CI",
        "TeamCity", "Bamboo", "Spinnaker", "Argo Workflows", "Tekton",
        "Drone CI", "Buildkite", "Azure Pipelines", "AWS CodePipeline",
        "AWS CodeBuild", "Harness", "Octopus Deploy", "GitOps", "CI/CD",
        "Continuous Integration", "Continuous Deployment", "Continuous Delivery",
        "Release Automation", "Deployment Pipelines", "Blue-Green Deployment",
        "Canary Deployment", "Feature Flags", "LaunchDarkly",
    ],
    "databases": [
        "PostgreSQL", "Postgres", "MySQL", "MongoDB", "Redis", "Cassandra",
        "Elasticsearch", "DynamoDB", "Snowflake", "BigQuery", "SQLite",
        "Oracle", "SQL Server", "MSSQL", "Neo4j", "CockroachDB", "TimescaleDB",
        "InfluxDB", "Couchbase", "HBase", "Memcached", "MariaDB", "Supabase",
        "PlanetScale", "Neon", "TiDB", "ScyllaDB", "ArangoDB", "FaunaDB",
        "Aerospike", "VoltDB", "YugabyteDB", "SingleStore", "ClickHouse",
        "Druid", "Presto", "Trino", "Databricks SQL", "Redshift", "Synapse",
    ],
    "vector_search": [
        "Pinecone", "Weaviate", "Qdrant", "Chroma", "FAISS", "Milvus",
        "pgvector", "LanceDB", "Deep Lake", "Vald", "Vespa", "Typesense",
        "Redis Vector", "Elasticsearch KNN", "OpenSearch KNN",
    ],
    "ai_ml": [
        "TensorFlow", "PyTorch", "Keras", "Scikit-learn", "sklearn",
        "XGBoost", "LightGBM", "CatBoost", "Hugging Face", "Transformers",
        "LangChain", "LlamaIndex", "LangGraph", "OpenAI", "Anthropic",
        "Claude", "GPT", "GPT-4", "BERT", "LLM", "SLM", "RAG", "RLHF",
        "LoRA", "Fine-tuning", "Prompt Engineering", "Agentic AI",
        "Multi-agent", "Embedding", "Vector Search", "ONNX", "TensorRT",
        "CUDA", "cuDNN", "Triton", "vLLM", "TGI", "Ollama", "MLflow",
        "Weights & Biases", "WandB", "DVC", "Ray", "Ray Tune", "Optuna",
        "AutoML", "H2O", "Spark MLlib", "Stable Diffusion", "Whisper",
        "CLIP", "YOLO", "OpenCV", "spaCy", "NLTK", "Gensim", "Prophet",
        "ARIMA", "Time Series", "Computer Vision", "NLP", "Reinforcement Learning",
        "Deep Learning", "Machine Learning", "Neural Network",
        "Recommendation Systems", "Anomaly Detection", "A/B Testing",
        "Feature Engineering", "Model Serving", "Model Registry",
        "Experiment Tracking", "Data Labeling", "Active Learning",
        "Federated Learning", "Quantization", "Distillation",
    ],
    "data_engineering": [
        "Apache Spark", "Spark", "PySpark", "Apache Kafka", "Kafka",
        "Apache Airflow", "Airflow", "Apache Flink", "Flink", "dbt",
        "Databricks", "Hadoop", "HDFS", "Hive", "Presto", "Trino",
        "Dask", "Pandas", "NumPy", "Polars", "Great Expectations",
        "Airbyte", "Fivetran", "Stitch", "Informatica", "Talend",
        "NiFi", "Apache Beam", "Beam", "Delta Lake", "Apache Iceberg",
        "Apache Hudi", "dbt Core", "dbt Cloud", "Prefect", "Dagster",
        "Luigi", "Kedro", "Feast", "ETL", "ELT", "Data Pipeline",
        "Data Lake", "Data Warehouse", "Data Lakehouse", "Streaming",
        "Batch Processing", "Change Data Capture", "CDC", "Debezium",
        "Kafka Connect", "Schema Registry", "Data Catalog", "Apache Atlas",
    ],
    "observability": [
        "Prometheus", "Grafana", "Datadog", "New Relic", "Splunk",
        "ELK Stack", "Logstash", "Kibana", "Fluentd", "Jaeger", "Zipkin",
        "OpenTelemetry", "PagerDuty", "OpsGenie", "Dynatrace",
        "AppDynamics", "Honeycomb", "Lightstep", "Loki", "Tempo",
        "Grafana Alloy", "Sentry", "Rollbar", "Bugsnag", "CloudWatch",
        "Azure Monitor", "Google Cloud Monitoring", "Instana", "Elastic APM",
    ],
    "security": [
        "OAuth", "OAuth 2.0", "JWT", "SAML", "OIDC", "SSO", "RBAC", "ABAC",
        "Zero Trust", "PKI", "TLS", "SSL", "mTLS", "OWASP", "Penetration Testing",
        "SIEM", "SOAR", "PAM", "HashiCorp Vault", "Snyk", "SonarQube",
        "DAST", "SAST", "SOC 2", "SOC2", "GDPR", "HIPAA", "PCI DSS", "FedRAMP",
        "NIST", "ISO 27001", "Vulnerability Assessment", "Threat Modeling",
        "Security Audit", "Compliance", "CyberArk", "Okta", "Auth0",
        "Cloudflare", "WAF", "DDoS Protection", "Key Management",
        "Certificate Management", "Secrets Management", "Security Scanning",
        "Container Security", "Network Security", "Cloud Security",
        "Encryption", "AES", "RSA", "HTTPS", "CORS", "Rate Limiting",
        "Input Validation", "XSS Prevention", "CSRF Protection",
        "Security Headers", "Content Security Policy", "CSP",
    ],
    "testing": [
        "pytest", "Jest", "Mocha", "Cypress", "Selenium", "Playwright",
        "Puppeteer", "JUnit", "TestNG", "Postman", "Newman", "k6", "Locust",
        "Gatling", "Mockito", "unittest", "PyTest", "Vitest",
        "Testing Library", "Storybook", "Pact", "Load Testing",
        "Performance Testing", "Unit Testing", "Integration Testing",
        "E2E Testing", "TDD", "BDD", "Contract Testing", "Chaos Engineering",
        "Artillery", "Vegeta", "Karate", "RestAssured", "WireMock",
    ],
    "mobile": [
        "React Native", "Flutter", "iOS", "Android", "Swift", "Kotlin",
        "Expo", "Xamarin", "Ionic", "Cordova", "PWA", "SwiftUI",
        "Jetpack Compose", "App Store", "Play Store", "Mobile Development",
        "Kotlin Multiplatform", "Capacitor",
    ],
    "methodology": [
        "Agile", "Scrum", "Kanban", "SAFe", "DevSecOps", "SRE", "GitOps",
        "Microservices", "Serverless", "Event-Driven", "Event Sourcing",
        "CQRS", "Domain-Driven Design", "DDD", "SOA", "Clean Architecture",
        "Twelve-Factor", "Design Patterns", "SOLID", "System Design",
        "Distributed Systems", "High Availability", "Fault Tolerance",
        "Scalability", "Performance Optimization", "Technical Debt",
        "Pair Programming", "Code Review", "Architecture Review",
    ],
    "tools": [
        "Git", "GitHub", "GitLab", "Bitbucket", "JIRA", "Confluence",
        "Notion", "Linear", "Figma", "Slack", "VS Code", "IntelliJ",
        "PyCharm", "Postman", "Insomnia", "Tableau", "Power BI", "Looker",
        "Metabase", "Linux", "Unix", "Nginx", "Apache", "Caddy",
        "Kafka UI", "pgAdmin", "DBeaver", "DataGrip", "Robo 3T",
        "Lens", "k9s", "Telepresence", "Skaffold",
    ],
    "analytics": [
        "Mixpanel", "Amplitude", "Google Analytics", "Segment", "Heap",
        "FullStory", "Hotjar", "PostHog", "Pendo", "Intercom",
        "Customer.io", "Braze", "CleverTap", "AppsFlyer", "Adjust",
        "Looker Studio", "Google Data Studio", "Metabase", "Redash",
        "Mode Analytics", "Chartio", "Periscope", "Retool",
        "Business Intelligence", "BI", "Data Visualization", "Dashboards",
        "A/B Testing", "Funnel Analysis", "Cohort Analysis", "Attribution",
        "Click-through Rate", "CTR", "Conversion Rate", "DAU", "MAU",
        "Event Tracking", "User Analytics", "Product Analytics",
        "Web Analytics", "Mobile Analytics", "Marketing Analytics",
    ],
    "performance": [
        "Caching", "Redis Cache", "Memcached", "CDN", "Content Delivery Network",
        "Load Balancing", "Load Balancer", "HAProxy", "Nginx Load Balancer",
        "Horizontal Scaling", "Vertical Scaling", "Auto Scaling",
        "Profiling", "Performance Profiling", "CPU Profiling", "Memory Profiling",
        "Benchmarking", "Performance Benchmarking", "Latency Optimization",
        "Throughput", "Response Time", "p99 Latency", "p95 Latency",
        "APM", "Application Performance Monitoring", "Flame Graph",
        "Connection Pooling", "Query Optimization", "Index Optimization",
        "Lazy Loading", "Eager Loading", "Pagination", "Infinite Scroll",
        "Compression", "Minification", "Code Splitting", "Tree Shaking",
        "Service Worker", "Progressive Web App", "HTTP/2", "HTTP/3",
        "gzip", "Brotli", "Image Optimization", "WebP",
    ],
}

# ── Skill classification for AI pipeline ────────────────────────────────────

# Methodology / soft-skill terms: used in ATS scoring but NEVER injected into bullets
SOFT_SKILLS_NEVER_IN_BULLETS: frozenset[str] = frozenset({
    "Agile", "Scrum", "Kanban", "SAFe", "Waterfall", "SDLC",
    "Pair Programming", "Code Review", "Architecture Review",
    "TDD", "BDD", "DevSecOps",
    "teamwork", "communication", "leadership", "collaboration",
    "problem-solving", "analytical", "detail-oriented",
})

# Terms that must never be extracted from JDs — false positives or noise
NOISE_FILTER_ALWAYS: frozenset[str] = frozenset({
    "Less",          # CSS preprocessor — normalised form matches common English "less"
    "Sass", "SASS",  # ambiguous in plain English
    "equal opportunity", "salary", "accommodation",
    "disability", "veteran", "EEO",
})

# _NOISE_NORM is computed after _norm() is defined below

# ── Boilerplate phrases to ignore when classifying sentences ────────────────
_BOILERPLATE_PHRASES: frozenset[str] = frozenset({
    "equal opportunity", "eeo", "affirmative action", "disability",
    "protected class", "race color religion", "national origin",
    "age discrimination", "competitive salary", "health insurance",
    "dental vision", "401k", "unlimited pto", "flexible hours",
    "remote work policy", "hybrid work", "relocation assistance",
    "visa sponsorship", "work authorization", "background check",
    "drug test", "security clearance", "team player", "self-starter",
    "detail oriented", "fast-paced environment", "dynamic environment",
    "passionate", "motivated individual", "excellent communication",
    "interpersonal skills", "verbal and written", "organizational skills",
    "multitask", "proactive", "results-driven", "customer focus",
    "growth mindset", "culture fit", "we offer", "we provide",
    "benefits include", "our team", "about us", "about the company",
    "we are looking", "you will be", "we are an equal",
})

# Signals that indicate a skill in this sentence is PREFERRED not required
_PREFERRED_SIGNALS: tuple[str, ...] = (
    "preferred", "nice to have", "bonus", "plus if", "ideally",
    "familiarity with", "exposure to", "not required", "a plus",
    "would be a plus", "advantageous", "desirable", "optionally",
    "knowledge of is a plus", "experience with is a plus",
)

# ── Build flat lookup structures ─────────────────────────────────────────────
_ALL_SKILLS: list[str] = []
for _skills_list in SKILLS.values():
    _ALL_SKILLS.extend(_skills_list)

# Normalisation: lowercase + remove dots and slashes
def _norm(text: str) -> str:
    return re.sub(r'[./]', '', text.lower()).strip()

# Normalised noise set — computed here so _norm() is available
_NOISE_NORM: frozenset[str] = frozenset(_norm(s) for s in NOISE_FILTER_ALWAYS)

# Precompute normalised skill strings
_NORM_SKILLS: list[tuple[str, str]] = [(s, _norm(s)) for s in _ALL_SKILLS]

# Word-list for single-word fuzzy matching (built once)
_SKILL_WORDS_NORM: list[str] = [n for _, n in _NORM_SKILLS if ' ' not in n and len(n) >= 5]


def _is_boilerplate(sentence: str) -> bool:
    s = sentence.lower()
    return any(phrase in s for phrase in _BOILERPLATE_PHRASES)


def _is_preferred(sentence: str) -> bool:
    s = sentence.lower()
    return any(sig in s for sig in _PREFERRED_SIGNALS)


def _extract_from_sentence(sentence: str) -> list[str]:
    """Return canonical skill names found in a single sentence."""
    text_norm = _norm(sentence)
    # Precompute word-level n-grams (1–4 words) from this sentence for fast lookup
    words = re.findall(r'[a-z0-9#+]+', text_norm)
    ngram_sets: dict[int, set[str]] = {n: set() for n in range(1, 5)}
    for n in range(1, 5):
        for i in range(len(words) - n + 1):
            ngram_sets[n].add(' '.join(words[i:i + n]))

    found: list[str] = []
    for canonical, skill_norm in _NORM_SKILLS:
        nwords = skill_norm.split()
        n = len(nwords)
        if n > 4:
            continue
        if skill_norm in ngram_sets[n]:
            found.append(canonical)
            continue
        # Fuzzy only for long single words (catches "reactjs" → "React.js", etc.)
        if n == 1 and len(skill_norm) >= 6:
            best = process.extractOne(
                skill_norm, ngram_sets[1],
                scorer=fuzz.ratio, score_cutoff=88,
            )
            if best:
                found.append(canonical)

    return found


def _deduplicate(skills: list[str]) -> list[str]:
    """Remove redundant shorter names when a longer canonical is already present."""
    result: list[str] = []
    seen: set[str] = set()
    norms = {_norm(s) for s in skills}
    for s in skills:
        sn = _norm(s)
        if sn in seen:
            continue
        # Skip if a longer skill already covers this (e.g. "Spark" vs "Apache Spark")
        is_subset = any(
            sn != other and sn in other
            for other in norms
        )
        if not is_subset:
            seen.add(sn)
            result.append(s)
    return result


@functools.lru_cache(maxsize=512)
def fuzzy_extract_skills(jd_text: str) -> dict:
    """
    Extract structured keywords from JD using local taxonomy + fuzzy matching.
    Cached by exact JD text — repeated calls return instantly.
    Returns {"required": [...], "nice_to_have": [...], "ignored": []}.
    """
    sentences = re.split(r'[.!?\n;]+', jd_text[:5000])

    required_set: set[str] = set()
    nice_set: set[str] = set()

    for sentence in sentences:
        sentence = sentence.strip()
        if len(sentence) < 8:
            continue
        if _is_boilerplate(sentence):
            continue

        found = _extract_from_sentence(sentence)
        if not found:
            continue

        if _is_preferred(sentence):
            nice_set.update(found)
        else:
            required_set.update(found)

    # Skills in both categories → required wins
    nice_set -= required_set

    required_final = _deduplicate(
        [s for s in required_set if _norm(s) not in _NOISE_NORM]
    )[:20]
    nice_final = _deduplicate(
        [s for s in nice_set if _norm(s) not in _NOISE_NORM]
    )[:10]

    return {
        "required":     sorted(required_final),
        "nice_to_have": sorted(nice_final),
        "ignored":      [],
    }


def filter_hard_technical(keywords: dict) -> dict:
    """
    Return a copy of the keyword dict with soft-skill and methodology terms
    removed. Call this before passing keywords to the AI tailor prompt so
    Agile / Scrum / Less never appear in REQUIRED KEYWORDS.
    """
    _soft_norm: frozenset[str] = frozenset(
        _norm(s) for s in SOFT_SKILLS_NEVER_IN_BULLETS
    )

    def _is_hard(kw: str) -> bool:
        n = _norm(kw)
        return n not in _soft_norm and n not in _NOISE_NORM

    return {
        "required":     [k for k in keywords.get("required", []) if _is_hard(k)],
        "nice_to_have": [k for k in keywords.get("nice_to_have", []) if _is_hard(k)],
    }
