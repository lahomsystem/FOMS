/** 직원이 지금 쓰는 옛 포장 스크립트. 시험은 `other-order-cases.ts` 에 있다. */
import factoryScript from '../../../static/js/shipment/foms-packing-factory.js?raw';
import factoryViewScript from '../../../static/js/shipment/foms-packing-factory-view.js?raw';
import listScript from '../../../static/js/shipment/foms-packing.js?raw';
import { otherOrderCases } from './other-order-cases';

otherOrderCases(() => { for (const script of [factoryViewScript, factoryScript, listScript]) new Function(script)(); });
