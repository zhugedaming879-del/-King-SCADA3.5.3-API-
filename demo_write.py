from kingscada import KingScadaClient

client = KingScadaClient(
    dll_path=r"E:\KingSCADA3.53\SDK\API\实时库\kxTVAPI.dll",
    server="192.168.254.249",
    port="8800",
    user="KVAdministrator",
    password="F93E1D6FA158C4D2153BC7F4B36CCD86"
)

client.connect()

result = client.write_tag(
    "A1_测试_浮点数",
    35.0
)

print(result)

value = client.read_tag(
    "A1_测试_浮点数"
)

print(value)