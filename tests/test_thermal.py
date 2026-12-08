"""案例：热计算——有循环风扇、湿度 ≤70% 时冬天不起雾；暖风 PTC 功率够用；呼吸一口能补够 CO₂。"""
import thermal as T

U_A = T.ua(T.SCHEMES["A 采用：不加任何板子，四面透明"], T.H_IN_FAN)


def test_no_fog_with_fan_at_design_rh():
    for _, t_in, t_out in T.CASES:
        surface = T.ACRYLIC.inner_surface_c(t_in, t_out, T.H_IN_FAN)
        assert T.max_rh_no_fog(t_in, surface) >= T.RH_LIMIT


def test_ptc_is_enough_in_all_winter_cases():
    k_water_air = T.RES_AIR_AREA_M2 * T.H_IN_FAN
    for t_in, t_out, lamp in [(T.DAY_SET_C, 10, T.LAMP_HEAT_IN_W), (T.NIGHT_SET_C, 10, 0), (T.NIGHT_SET_C, 5, 0)]:
        need = U_A * (t_in - t_out) - max(0.0, k_water_air * (T.ROOT_SET_C - t_in)) - lamp
        assert need <= T.PTC_W, (t_in, t_out, need)


def test_heating_water_alone_cannot_warm_the_air():
    """设计决定的依据：只靠营养液（21°C）给不了寒冷夜间空气需要的热量。"""
    k_water_air = T.RES_AIR_AREA_M2 * T.H_IN_FAN
    assert k_water_air * (T.ROOT_SET_C - T.NIGHT_SET_C) < U_A * (T.NIGHT_SET_C - 5)


def test_one_breath_reaches_1000ppm():
    litres_breath = (1000 - 400) * 1e-6 * T.AIR_VOLUME_M3 * 1000 / 0.04
    assert litres_breath <= 0.5
