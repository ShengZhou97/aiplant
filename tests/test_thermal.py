"""案例：热计算——春秋不贴保温、冬天 0°C 贴可拆 XPS 时不起雾、暖风 PTC 功率够用；呼吸一口能补够 CO₂。"""
import thermal as T

U_A = T.ua(T.SCHEME_A, T.H_IN_FAN)


def test_no_fog_with_fan_at_design_rh():
    """春秋（室温 10°C，不贴 XPS）：四面亚克力在 70% 湿度下都不起雾。"""
    for _, t_in, t_out in T.CASES:
        surface = T.ACRYLIC.inner_surface_c(t_in, t_out, T.H_IN_FAN)
        assert T.max_rh_no_fog(t_in, surface) >= T.RH_LIMIT


def test_winter_front_door_no_fog_at_winter_rh():
    """冬天（0°C，贴 XPS）：只剩前门，风扇正对前门吹时 65% 不起雾；贴了 XPS 的侧面更不会。"""
    for _, t_in, t_out in T.CASES_WINTER:
        door = T.ACRYLIC.inner_surface_c(t_in, t_out, T.H_IN_FAN_ON_DOOR)
        assert T.max_rh_no_fog(t_in, door) >= T.RH_LIMIT_WINTER
        side = T.ACRYLIC_XPS.inner_surface_c(t_in, t_out, T.H_IN_FAN)
        assert T.max_rh_no_fog(t_in, side) >= T.RH_LIMIT_WINTER


def test_ptc_is_enough_in_all_design_cases():
    for label, t_in, t_out, lamp, scheme in T.HEAT_CASES:
        if label.startswith("对照"):
            continue
        assert T.ptc_need(t_in, t_out, lamp, scheme) <= T.PTC_W, label


def test_xps_is_needed_at_zero_degrees():
    """设计决定的依据：0°C 不贴 XPS，白天 PTC 不够。"""
    assert T.ptc_need(T.DAY_SET_C, T.ROOM_COLD_C, T.LAMP_HEAT_IN_W, "A") > T.PTC_W


def test_heating_water_alone_cannot_warm_the_air():
    """设计决定的依据：只靠营养液（21°C）给不了冬夜空气需要的热量。"""
    k_water_air = T.RES_AIR_AREA_M2 * T.H_IN_FAN
    assert k_water_air * (T.ROOT_SET_C - T.NIGHT_SET_C) < T.ua(T.SCHEME_B, T.H_IN_FAN) * (T.NIGHT_SET_C - T.ROOM_COLD_C)


def test_one_breath_reaches_1000ppm():
    litres_breath = (1000 - 400) * 1e-6 * T.AIR_VOLUME_M3 * 1000 / 0.04
    assert litres_breath <= 0.5
