# Source documentation flowchart

This is the verified documentation pipeline, not an asserted application execution order. Individual references contain class/interface and direct self-call diagrams.

```mermaid
flowchart TD
  A[All src directories] --> B[File inventory and hashes]
  B --> C{Python source?}
  C -->|No| D[Retain in file inventory]
  C -->|Yes| E[Parse abstract syntax tree]
  E --> F[Find classes including nested declarations]
  F --> G[Record bases decorators and fields]
  F --> H[Document every declared method]
  H --> I[Signatures branches returns exceptions and calls]
  G --> J[Per-module class reference]
  I --> J
  J --> K[Class interface and self-call flowcharts]
  K --> L[Indexed documentation in docs]
```
