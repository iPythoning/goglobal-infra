# Configure an overseas AI network with an agent

Read the only maintained [goglobal-proxy-routing Skill](../skills/goglobal-proxy-routing/SKILL.md), its architecture and client references.

1. Confirm local execution permissions, client/core versions, target services and existing resources. Never send credentials or subscription URLs to chat.
2. Review the proposed policy: designated residential egress for Claude/LinkedIn/payments, a designated US VPS for ChatGPT, and platform-specific region groups. Verify applicability rather than assuming every platform supports these regions.
3. Review port isolation, private-value escaping and diagnostic output before using helpers. Do not run probing or reconnect fixes automatically.
4. Prepare a private candidate, validate with the actual supported core and preserve the original configuration.
5. Apply only within explicit authorization, using the verified client loading method. Do not stop a running core or close connections without permission.
6. Verify fresh business requests, routing and DNS separately; report failures, untested layers and rollback instructions. Configuration validity does not prove account eligibility or inference success.

The template requires existing network resources; it does not buy or provision them. [Network services](https://shop.paibaowork.com/products/jingtai-ip-geren).

[Historical observations](network-case-history.md) are not live proof of the new version. [中文](tutorial.zh-CN.md).
