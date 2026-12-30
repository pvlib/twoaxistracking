import numpy as np
import pandas as pd
import shapely
from shapely import geometry
from twoaxistracking import plotting


def _translate_geometry(geom, xoff, yoff):
    """Translate a Shapely geometry by vectorized (xoff, yoff) offsets."""
    base_coords = shapely.get_coordinates(geom)
    offsets = np.column_stack((xoff, yoff))
    shifted_coords = (
        base_coords[np.newaxis, :, :] + offsets[:, np.newaxis, :]
    ).reshape(-1, 2)
    templates = np.full(len(xoff), geom, dtype=object)
    return shapely.set_coordinates(templates, shifted_coords)


def _combine_geometries_by_group(geoms, group_ids):
    """Union translated geometries that share the same sorted group index."""
    unique_groups, inverse, counts = np.unique(
        group_ids, return_inverse=True, return_counts=True
    )
    starts = np.cumsum(counts) - counts
    single = counts == 1
    multi = ~single
    combined = np.empty(len(unique_groups), dtype=object)
    if np.any(single):
        combined[single] = geoms[starts[single]]
    if np.any(multi):
        multi_mask = multi[inverse]
        multi_counts = counts[multi]
        multi_rows = np.repeat(np.arange(len(multi_counts)), multi_counts)
        multi_starts = np.repeat(
            np.cumsum(multi_counts) - multi_counts, multi_counts
        )
        multi_cols = np.arange(multi_mask.sum()) - multi_starts
        grid = np.full(
            (len(multi_counts), int(multi_counts.max())), None, dtype=object
        )
        grid[multi_rows, multi_cols] = geoms[multi_mask]
        combined[multi] = shapely.union_all(grid, axis=1)
    return unique_groups, combined


def _shaded_fraction_scalar(solar_elevation, solar_azimuth,
                            total_collector_geometry,
                            active_collector_geometry,
                            min_tracker_spacing, tracker_distance,
                            relative_azimuth, relative_slope,
                            slope_azimuth=0, slope_tilt=0,
                            max_shading_elevation=90, plot=False,
                            return_geometries=False):
    # If the sun is below the horizon, set the shaded fraction to nan
    if solar_elevation < 0:
        shaded_fraction = np.nan
        if return_geometries:
            # Both geometries are set as empty
            return shaded_fraction, {'unshaded_geometry': geometry.Polygon(),
                                     'shading_geometries': []}
        else:
            return shaded_fraction

    # Set shaded fraction to 0 (unshaded) if solar elevation is higher than
    # max_shading_elevation
    elif solar_elevation > max_shading_elevation:
        shaded_fraction = 0  # no shading
        if return_geometries:
            # Unshaded area is equal to the active area, shading geometries
            # is set as empty as there is no intersection with the active area
            return shaded_fraction, {
                'unshaded_geometry': active_collector_geometry,
                'shading_geometries': [],
            }
        else:
            return shaded_fraction

    # Set shaded fraction to 1 (fully shaded) if the solar elevation is below
    # the horizon line caused by the tilted ground
    elif solar_elevation <= horizon_elevation_angle(
            solar_azimuth, slope_azimuth, slope_tilt):
        shaded_fraction = 1  # completely shaded
        if return_geometries:
            # Both geometries are set as empty
            return shaded_fraction, {'unshaded_geometry': geometry.Polygon(),
                                     'shading_geometries': []}
        else:
            return shaded_fraction

    tracker_distance = np.asarray(tracker_distance)
    relative_azimuth = np.asarray(relative_azimuth)
    relative_slope = np.asarray(relative_slope)

    azimuth_difference = solar_azimuth - relative_azimuth

    # Create mask to only calculate shading for collectors within +/-90° view
    mask = np.cos(np.deg2rad(azimuth_difference)) > 0

    xoff = tracker_distance[mask] * np.sin(np.deg2rad(azimuth_difference[mask]))
    yoff = (
        -tracker_distance[mask]
        * np.cos(np.deg2rad(azimuth_difference[mask]))
        * np.sin(np.deg2rad(solar_elevation - relative_slope[mask]))
        / np.cos(np.deg2rad(relative_slope[mask]))
    )

    within_spacing = np.hypot(xoff, yoff) < min_tracker_spacing
    xoff = xoff[within_spacing]
    yoff = yoff[within_spacing]

    # Initialize the unshaded area as the active collector area
    unshaded_geometry = active_collector_geometry
    shading_geometries = []
    if len(xoff) > 0:
        translated = _translate_geometry(total_collector_geometry, xoff, yoff)
        combined_shading = (
            translated[0] if len(translated) == 1
            else shapely.union_all(translated)
        )
        unshaded_geometry = shapely.difference(
            active_collector_geometry, combined_shading
        )
        if plot or return_geometries:
            shading_geometries = translated.tolist()

    if plot:
        plotting._plot_shading(active_collector_geometry, unshaded_geometry,
                               shading_geometries, min_tracker_spacing)

    shaded_fraction = 1 - unshaded_geometry.area / active_collector_geometry.area
    if return_geometries:
        return shaded_fraction, {'unshaded_geometry': unshaded_geometry,
                                 'shading_geometries': shading_geometries}
    else:
        return shaded_fraction


def _shaded_fraction_vectorized(solar_elevation, solar_azimuth,
                                total_collector_geometry,
                                active_collector_geometry,
                                min_tracker_spacing, tracker_distance,
                                relative_azimuth, relative_slope,
                                slope_azimuth=0, slope_tilt=0,
                                max_shading_elevation=90):
    el_arr = np.asarray(solar_elevation, dtype=float)
    az_arr = np.asarray(solar_azimuth, dtype=float)
    tracker_distance = np.asarray(tracker_distance, dtype=float)
    relative_azimuth = np.asarray(relative_azimuth, dtype=float)
    relative_slope = np.asarray(relative_slope, dtype=float)

    shaded_fractions = np.zeros(len(el_arr), dtype=float)
    below_zero = el_arr < 0
    shaded_fractions[below_zero] = np.nan

    remaining = (~below_zero) & (el_arr <= max_shading_elevation)
    remaining_idx = np.flatnonzero(remaining)
    if len(remaining_idx) == 0:
        return shaded_fractions

    horizon = horizon_elevation_angle(
        az_arr[remaining_idx], slope_azimuth, slope_tilt
    )
    below_horizon = el_arr[remaining_idx] <= horizon
    shaded_fractions[remaining_idx[below_horizon]] = 1.0

    active_idx = remaining_idx[~below_horizon]
    if len(active_idx) == 0:
        return shaded_fractions

    az_diff_rad = np.deg2rad(
        az_arr[active_idx, np.newaxis] - relative_azimuth[np.newaxis, :]
    )
    cos_az = np.cos(az_diff_rad)
    t_local, k_idx = np.nonzero(cos_az > 0)
    if len(t_local) == 0:
        return shaded_fractions

    dist_k = tracker_distance[k_idx]
    slope_k = relative_slope[k_idx]
    xoff = dist_k * np.sin(az_diff_rad[t_local, k_idx])
    yoff = (
        -dist_k
        * cos_az[t_local, k_idx]
        * np.sin(np.deg2rad(el_arr[active_idx[t_local]] - slope_k))
        / np.cos(np.deg2rad(slope_k))
    )

    txmin, tymin, txmax, tymax = total_collector_geometry.bounds
    axmin, aymin, axmax, aymax = active_collector_geometry.bounds
    within = (
        (np.hypot(xoff, yoff) < min_tracker_spacing)
        & (xoff > axmin - txmax)
        & (xoff < axmax - txmin)
        & (yoff > aymin - tymax)
        & (yoff < aymax - tymin)
    )
    t_hit = t_local[within]
    if len(t_hit) == 0:
        return shaded_fractions

    translated = _translate_geometry(
        total_collector_geometry, xoff[within], yoff[within]
    )
    unique_t, combined_shading = _combine_geometries_by_group(
        translated, t_hit
    )
    unshaded = shapely.difference(active_collector_geometry, combined_shading)
    shaded_fractions[active_idx[unique_t]] = (
        1.0 - shapely.area(unshaded) / active_collector_geometry.area
    )
    return shaded_fractions


def horizon_elevation_angle(azimuth, slope_azimuth, slope_tilt):
    """Calculate horizon elevation angle caused by a sloped field.

    Parameters
    ----------
    azimuth : array-like
        Azimuth angle for which the horizon elevation angle is to be calculated
        [degrees]
    slope_azimuth : float
        Direction of normal to slope on horizontal [degrees]
    slope_tilt : float
        Tilt of slope relative to horizontal [degrees]

    Returns
    -------
    horizon_elevation_angle : float
        Horizon elevation angle [degrees]
    """
    horizon_elevation_angle = np.rad2deg(np.arctan(
        - np.cos(np.deg2rad(slope_azimuth - azimuth))
        * np.tan(np.deg2rad(slope_tilt))))
    # Horizon elevation angle cannot be less than zero
    horizon_elevation_angle = np.clip(horizon_elevation_angle, a_min=0, a_max=None)
    return horizon_elevation_angle


def shaded_fraction(solar_elevation, solar_azimuth,
                    total_collector_geometry, active_collector_geometry,
                    min_tracker_spacing, tracker_distance, relative_azimuth,
                    relative_slope, slope_azimuth=0, slope_tilt=0,
                    max_shading_elevation=90, plot=False,
                    return_geometries=False):
    """Calculate the shaded fraction for any layout of two-axis tracking collectors.

    Parameters
    ----------
    solar_elevation: float or array-like
        Solar elevation angle in degrees.
    solar_azimuth: float or array-like
        Solar azimuth angle in degrees.
    total_collector_geometry: :py:class:`Shapely Polygon <Polygon>`
        Polygon corresponding to the total collector area.
    active_collector_geometry: :py:class:`Shapely Polygon <Polygon>` or :py:class:`MultiPolygon`
        One or more polygons defining the active collector area.
    min_tracker_spacing: float
        Minimum distance between collectors. Used for selecting possible
        shading collectors.
    tracker_distance: array-like
        Distances between neighboring trackers and reference tracker.
    relative_azimuth: array-like
        Relative azimuth between neigboring trackers and reference tracker.
    relative_slope: array-like
        Slope between neighboring trackers and reference tracker. A positive
        slope means neighboring collector is higher than reference collector.
    slope_azimuth : float, optional
        Direction of normal to slope on horizontal [degrees]. Used to determine
        horizon shading.
    slope_tilt : float, default : 0
        Tilt of slope relative to horizontal [degrees]. Used to determine
        horizon shading.
    max_shading_elevation : float, default : 90
        The maximum elevation angle for which shading may occur. Specifying the
        ``max_shading_elevation`` skips the calculations for which the solar
        elevation angle is higher and sets the shaded fraction to zero.
        This reduces the calculation time and results in the same output
        assuming the correct value has been provided.
    plot: bool, default: False
        Whether to plot the projected shadows and unshaded area.
    return_geometries: bool, default: False
        Whether to return the geometries of the unshaded area and the shading
        areas. Only supported when ``solar_elevation`` and ``solar_azimuth``
        are scalar.

    Returns
    -------
    shaded_fraction: float or array-like
        Shaded fraction for the specific solar position(s) and field layout.
        When ``solar_elevation`` is array-like, the returned container matches
        its type (``pandas.Series``, ``numpy.ndarray``, or ``list``).
    geometries: dict
        A dictionary with the keys {'unshaded_geometry', 'shading_geometries'}.
        ``unshaded_geometry`` is a shapely Polygon or MultiPolygon representing
        the unshaded subset of ``active_collector_geometry``.
        ``shading_geometries`` is a list of shapely Polygons representing the
        ``total_collector_geometries`` of neighboring collectors within the
        shaded collector's field of view. Only returned if
        ``return_geometries`` is True.
    """
    if np.isscalar(solar_elevation):
        return _shaded_fraction_scalar(
            solar_elevation=solar_elevation,
            solar_azimuth=solar_azimuth,
            total_collector_geometry=total_collector_geometry,
            active_collector_geometry=active_collector_geometry,
            min_tracker_spacing=min_tracker_spacing,
            tracker_distance=tracker_distance,
            relative_azimuth=relative_azimuth,
            relative_slope=relative_slope,
            slope_azimuth=slope_azimuth,
            slope_tilt=slope_tilt,
            max_shading_elevation=max_shading_elevation,
            plot=plot,
            return_geometries=return_geometries,
        )

    if return_geometries:
        raise ValueError(
            'return_geometries=True is only supported for scalar solar '
            'positions.'
        )

    if plot:
        results = [
            _shaded_fraction_scalar(
                solar_elevation=elevation,
                solar_azimuth=azimuth,
                total_collector_geometry=total_collector_geometry,
                active_collector_geometry=active_collector_geometry,
                min_tracker_spacing=min_tracker_spacing,
                tracker_distance=tracker_distance,
                relative_azimuth=relative_azimuth,
                relative_slope=relative_slope,
                slope_azimuth=slope_azimuth,
                slope_tilt=slope_tilt,
                max_shading_elevation=max_shading_elevation,
                plot=True,
                return_geometries=False,
            )
            for elevation, azimuth in zip(solar_elevation, solar_azimuth)
        ]
    else:
        results = _shaded_fraction_vectorized(
            solar_elevation=solar_elevation,
            solar_azimuth=solar_azimuth,
            total_collector_geometry=total_collector_geometry,
            active_collector_geometry=active_collector_geometry,
            min_tracker_spacing=min_tracker_spacing,
            tracker_distance=tracker_distance,
            relative_azimuth=relative_azimuth,
            relative_slope=relative_slope,
            slope_azimuth=slope_azimuth,
            slope_tilt=slope_tilt,
            max_shading_elevation=max_shading_elevation,
        )

    if isinstance(solar_elevation, pd.Series):
        return pd.Series(results, index=solar_elevation.index)
    elif isinstance(solar_elevation, np.ndarray):
        return np.asarray(results, dtype=float)
    else:
        return results.tolist() if isinstance(results, np.ndarray) else results
