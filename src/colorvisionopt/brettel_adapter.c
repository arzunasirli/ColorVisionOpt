/* Float-output adapter for the pinned libDaltonLens tritan projection.
 * The upstream parameters and half-plane rule are used at severity 1.
 * Return the projection before clipping and byte encoding for metric analysis.
 */
#include "libDaltonLens.c"

void cvo_brettel_tritan(const float *input, float *output, size_t count)
{
    const struct DLBrettel1997Params *params = &brettel_tritan_params;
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
