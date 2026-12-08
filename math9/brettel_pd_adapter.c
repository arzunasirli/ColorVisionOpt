/* Float-output adapter for the vendored (unmodified) libDaltonLens Brettel 1997 projection,
 * for protan (0), deutan (1) and tritan (2) dichromacy at severity 1.
 * Same parameters and half-plane rule as upstream; output is returned before clipping.
 */
#include "libDaltonLens.c"

void cvo_brettel(int kind, const float *input, float *output, size_t count)
{
    const struct DLBrettel1997Params *params =
        kind == 0 ? &brettel_protan_params : kind == 1 ? &brettel_deutan_params : &brettel_tritan_params;
    const float *normal = params->separationPlaneNormalInRgb;
    for (size_t i = 0; i < count; ++i) {
        const float *rgb = input + 3 * i;
        float dot = rgb[0] * normal[0] + rgb[1] * normal[1] + rgb[2] * normal[2];
        const float *matrix = dot >= 0 ? params->rgbCvdFromRgb_1 : params->rgbCvdFromRgb_2;
        for (size_t channel = 0; channel < 3; ++channel) {
            const float *row = matrix + 3 * channel;
            output[3 * i + channel] = row[0] * rgb[0] + row[1] * rgb[1] + row[2] * rgb[2];
        }
    }
}
