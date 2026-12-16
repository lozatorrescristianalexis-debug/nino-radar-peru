"""Iterate local series without loading the national daily panel into memory."""

from . import loader


def daily_groups(data, level, regions):
    if level == "region":
        yield from loader.load_regions_daily(data).groupby("region_code")
    else:
        for region in regions:
            local = loader.load_provinces_daily(data, region_code=region, with_metadata=True)
            yield from local.groupby("province_code")
