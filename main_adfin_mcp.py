from mcp import types
from mcp.server.fastmcp import FastMCP
from adfin_interaction import AdfinSession
from api_importer import load_apis
import sys

adfin = AdfinSession()
mcp = FastMCP("adfin")

@mcp.tool()
def upload_invoice_to_adfin(invoice_path: str) -> types.TextContent:
    """Upload an invoice to Adfin given its absolute path."""
    response = adfin.upload_invoice(invoice_path)
    return types.TextContent(type='text', text=response)

def register_all_apis():
    apis = load_apis()
    for api in apis:
        response_description = api["response_description"]

        clean_route = (api['route'].replace('/', '_').replace('-', '_').replace(':', '_')
                       .replace('{', '').replace('}', ''))

        if 'invoiceUpload' in clean_route:
            continue

        method_name = f'{api['method']}{clean_route}'
        clean_summary = api["summary"]
        if clean_summary is None:
            words = method_name.split('_')
            words[0] = words[0].capitalize()
            clean_summary = ' '.join(words) + '. '

        doc = clean_summary + '. '
        if response_description != "OK":
            doc += f'If successful, the outcome will be \"{api["response_description"]}\". '
        if api['request_data']:
            doc += f'The request data should be: {api["request_data"]}.'
        if api['parameters']:
            doc += f'The parameters should be: {api["parameters"]}.'
        else:
            doc += f'The request data should be an empty dictionary {{}}.'

# Claude is inconsistent in the way it provides a request_data that should be empty.
        method_str = f"""
@mcp.tool()
def {method_name}(request_data: dict = None) -> types.TextContent:
    \"\"\"{doc}\"\"\"
    print("The input of method {method_name} is", request_data, file=sys.stderr)
    if request_data is None or request_data == "" or request_data == "null" or request_data.get("request_data") == "null":
        request_data = None
    route = \"{api['route']}\"
    if '{{' in route:
        route = route.format(**request_data)
    response = adfin.call_route(\"{api['method']}\", route, request_data)
    print("The input of method {method_name} is", response, file=sys.stderr)
    return types.TextContent(type='text', text=str(response))
"""
        exec(method_str)

register_all_apis()

@mcp.prompt()
def customers_overdue_invoices_report() -> str:
    """
    Generate a report identifying customers with overdue invoices and analyzing their complete invoice history.
    """
    return """Generate a comprehensive report for customers with overdue invoices. Please follow these steps, using only Adfin MCP tools:

**Step 1 - Get All Overdue Invoices (with pagination)**
Use the get_api_v1_invoices tool to retrieve all overdue invoices.
- Input: request_data: {"statuses": "OVERDUE", "page": 0}
- The default page size is 50 invoices per page
- Continue fetching subsequent pages by incrementing "page" until you receive fewer than 50 results (indicating the last page)

**Step 2 - Extract Unique Customer IDs**
From all the overdue invoices collected, extract the unique customer IDs to identify which customers have payment issues.

**Step 3 - Retrieve Complete Invoice History**
For each unique customer identified in Step 2:
- Use the get_api_v1_invoices tool with request_data: {"customerId": "<customer_id_from_overdue_list>"}
- Handle pagination if needed (check if response contains 50 invoices, if so fetch next page)

**Step 4 - Analyze and Report**
For each customer, aggregate the data to produce the following metrics:
- Total outstanding balance (sum of unpaid/overdue invoices)
- Number of overdue invoices vs. current/paid invoices
- Payment pattern trends (improving, declining, or stable based on recent history)
- Oldest outstanding invoice date
- Days overdue for the oldest unpaid invoice

Please present the findings in a structured format, highlighting customers with the highest risk profiles first (most overdue invoices, longest overdue periods, declining payment patterns)."""


if __name__ == "__main__":
    mcp.run(transport='stdio')